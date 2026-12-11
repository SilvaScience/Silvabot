"""
Measurement classes for different types of measurements. Each measurement creates a new thread that runs until the
measurement has finished or was requested to stop. Measurements can send signals to both the Main script as well to a
separate DataHandling script. At the beginning of each measurements, parameter are read from Main script and remain
until the measurement has finished.
"""

import time
import re
from PyQt5 import QtCore
import numpy as np
import h5py
import os
import pyqtgraph as pg
# from jki_python_bridge_for_labview import labview as lv

# Measurement to acquire one spectrum
class AcquireMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)

    def __init__(self,devices, parameter):
        super(AcquireMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        self.terminate = False
        self.acquire_measurement = True

    def run(self):
        if not self.terminate:  # check whether stopping measurement is called
            self.sendProgress.emit(50)
            if hasattr(self.spectrometer, 'shutter'):
                self.spectrometer.start_acquisition()
            self.wls = np.array(self.spectrometer.get_wavelength())
            self.take_spectrum()
            print(time.strftime('%H:%M:%S') + ' Finished')
            if hasattr(self.spectrometer, 'shutter'):
                self.spectrometer.stop_acquisition()
            self.sendProgress.emit(100)

    def take_spectrum(self):
        self.spec = np.array(self.spectrometer.get_intensities())
        self.sendSpectrum.emit(self.wls, self.spec)

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')


# Measurement to continuously view spectra
class ViewMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendClear = QtCore.pyqtSignal()

    def __init__(self, devices, parameter):
        super(ViewMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        self.terminate = False

    def run(self):
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.start_acquisition()
        while not self.terminate:  # check whether stopping measurement is called
            t = time.time()
            self.sendProgress.emit(50)
            self.wls = np.array(self.spectrometer.get_wavelength())
            self.spec = np.array(self.spectrometer.get_intensities())
            self.sendClear.emit()
            self.sendSpectrum.emit(self.wls, self.spec)

            # limit too fast acquistion for computation
            if time.time() - t < 0.02:
                time.sleep(0.02)
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.stop_acquisition()
        # Finish measurement when loop is terminated
        print(time.strftime('%H:%M:%S') + ' Finished')
        self.sendProgress.emit(100)

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')


# Measurement to continuously acquire spectra and concatenate in DataHandling
class RunMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)

    def __init__(self, devices, parameter):
        super(RunMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        self.terminate = False
        print(time.strftime('%H:%M:%S') + 'Run started')

    def run(self):
        self.sendProgress.emit(0)
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.start_acquisition()
        while not self.terminate:  # loop runs until requested stop
            t1 = time.time()
            self.wls = np.array(self.spectrometer.get_wavelength())
            self.spec = np.array(self.spectrometer.get_intensities())

            # send data
            self.sendSpectrum.emit(self.wls, self.spec)
            progress = 50
            self.sendProgress.emit(progress)

            # limit too fast acquistion for computation
            if time.time() - t1 < 0.02:
                time.sleep(0.02)
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.stop_acquisition()
        print(time.strftime('%H:%M:%S') + ' Finished')
        self.sendProgress.emit(100)
        return

    #  initiate controlled stop by enableing terminate statement, that is frequently queried in run code
    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + 'Request Stop')


class BackgroundMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendSave = QtCore.pyqtSignal(str, str)

    def __init__(self, devices, parameter, scans, filename, comments):
        super(BackgroundMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        self.summedspec = []
        self.scans = scans
        self.filename = filename[:filename.rfind('/') + 1] + 'Background'
        print(filename[:filename.rfind('/') + 1] + 'Background')
        self.comments = comments
        self.terminate = False

    def run(self):
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.start_acquisition()
        if not self.terminate:  # check whether stopping measurement is called
            self.summedspec = np.array(self.spectrometer.get_intensities())
            for i in range(self.scans - 1):
                self.sendProgress.emit((i + 1) / self.scans * 100)
                self.wls = np.array(self.spectrometer.get_wavelength())
                self.spec = np.array(self.spectrometer.get_intensities())
                self.summedspec = self.summedspec + self.spec
            self.spec = self.summedspec / self.scans
            if hasattr(self.spectrometer, 'shutter'):
                self.spectrometer.stop_acquisition()
            self.sendSpectrum.emit(self.wls, self.spec)
            self.sendSave.emit(self.filename, self.comments)
            self.sendProgress.emit(100)
            print(time.strftime('%H:%M:%S') + 'Background acquired')

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

# Measurement to acquire spectra according to a time array defined by the user. Shutter commands are enabled
class KineticMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendProgress = QtCore.pyqtSignal(float)
    sendParameter = QtCore.pyqtSignal(str, float)
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)

    def __init__(self, devices, parameter, kinetic_interval):
        super(KineticMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        #self.orpheus = devices['thorlabs_shutter']
        self.kinetic_interval = kinetic_interval
        self.wls = []
        self.spec = []
        self.terminate = False
        self.t_curr_step = 0
        self.t0 = 0
        try:  # extract max time of measurement series to calculate progress
            self.max_time = float(re.findall('[0-9]+[.]', kinetic_interval[-1])[0])
        except:
            try:
                self.max_time = float(re.findall('[0-9]+[.]', kinetic_interval[-2])[0])
            except:
                self.max_time = float(kinetic_interval[-1][0])

    def run(self):
        print(time.strftime('%H:%M:%S') + 'Run Kinetic Measurement')
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.start_acquisition()
        if not self.terminate:
            # get wls and start time
            self.wls = np.array(self.spectrometer.get_wavelength())
            self.t0 = time.time()

            # get commands from kinetic_interval
            for k in self.kinetic_interval:
                if not self.terminate:
                    # shutter command or waiting time
                    if isinstance(k, str):  # shutter command
                        if k == 'open':
                            print('open shutter')
                            self.sendParameter.emit('fast_shutter', 100)
                            wait = 0.05
                            time.sleep(wait)
                        elif k == 'close':
                            print('close shutter')
                            self.sendParameter.emit('fast_shutter', 0)
                            wait = 0.05
                            time.sleep(wait)

                        # open, acquire, close and wait
                        elif k[0] == 'p':
                            # set spectrometer in probe trigger mode
                            self.spectrometer.probe_trigger = True
                            self.t_curr_step = float(k[1:])
                            # wait
                            wait_time = self.t0 + float(k[1:]) - time.time()
                            if wait_time > 0:
                                time.sleep(wait_time)
                            else:
                                print('Waiting time before probe cycle negative:' + str(wait_time))
                            self.probe_cycle()
                            self.sendProgress.emit(float(k[1:]) / self.max_time * 100)

                    # acquire spectrum and wait
                    elif isinstance(k, np.ndarray):  # waiting command
                        for j in k:
                            if not self.terminate:
                                self.t_curr_step = j
                                self.spec = np.array(self.spectrometer.get_intensities())
                                self.sendSpectrum.emit(self.wls, self.spec)
                                self.sendProgress.emit(j / self.max_time * 100)
                                t3 = time.time()
                                wait_time = self.t0 + self.t_curr_step - t3

                                if wait_time > 0:
                                    time.sleep(wait_time)
                                else:
                                    print('Waiting time negative:' + str(wait_time))

                    else:
                        print('Unknown instance in kinetic interval')
        if hasattr(self.spectrometer, 'shutter'):
            self.spectrometer.stop_acquisition()
        self.sendProgress.emit(100)
        self.spectrometer.probe_trigger = False
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    # helper functions  self.sendSpectrum.emit(self.wls, self.spec)
    def probe_cycle(self):
        # open shutter
        t1 = time.time()
        self.sendParameter.emit('fast_shutter', 100)
        # acquire
        if not self.terminate:
            self.spec = np.array(self.spectrometer.get_intensities())
            # close shutter
            self.sendParameter.emit('fast_shutter', 0)
            self.sendSpectrum.emit(self.wls, self.spec)
            t2 = time.time()
            print('Open time: ' + str(t2 - t1))

            #  initiate controlled stop by enableing terminate statement, that is frequently queried in run code

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')


class TSeriesMeasurement(QtCore.QThread):
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, parameter, T_series, T_stab_time, two_sources, ref_power, int_time_WL, int_time_orpheus,
                 spectra_avg, power_dep, filter_pos, int_times,sequence_check,sequence_text):
        super(TSeriesMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.cryostat = devices['cryostat']
        self.T_series = T_series
        self.T_stab_time = T_stab_time
        self.two_sources = two_sources
        self.ref_power = ref_power
        self.int_time_WL = int_time_WL
        self.int_time_orpheus = int_time_orpheus
        self.spectra_avg = spectra_avg
        self.wls = []
        self.spec = []
        self.terminate = False
        self.power_dep = power_dep
        self.filter_ard_pos = []
        self.filter_thor_pos = []
        self.int_times = []
        try:
            for s in re.split(',', filter_pos):
                self.filter_ard_pos = np.append(self.filter_ard_pos, int(s[1:]))
                self.filter_thor_pos = np.append(self.filter_thor_pos, int(s[0]))
            for s in re.split(',', int_times):
                self.int_times = np.append(self.int_times, int(s))
        except ValueError:
            print('WARNING: Assigning filter pos did not work')
        try:
            self.sequence = re.split(',', sequence_text)
        except ValueError:
            print('WARNING: Splitting sequence line text did not work')
        self.sequence_check = sequence_check

    def run(self):
        print(time.strftime('%H:%M:%S') + ' Run T Series Measurement')
        if not self.terminate:

            # initialize T dependent measurement
            self.sendProgress.emit(1)
            self.wls = np.array(self.spectrometer.get_wavelength())
            n = 0

            # loop over temperatures
            for temperature in self.T_series:
                n = n + 1
                self.sendParameter.emit('set_T', temperature)

                # wait to reach temperature
                T_current = self.cryostat.parameter_dict['current_T']
                while not abs(T_current - temperature) < 0.5:
                    if not self.terminate:
                        T_current = self.cryostat.parameter_dict['current_T']
                        print(time.strftime('%H:%M:%S') + ' Waiting for Temperature')
                        time.sleep(5)
                    else:
                        break
                print(time.strftime('%H:%M:%S') + ' Temperature setpoint reached: ' + str(temperature) + ' K')
                print(time.strftime('%H:%M:%S') + ' Let stabilize')
                time.sleep(self.T_stab_time)

                # measure
                if not self.terminate:
                    if self.sequence_check:
                        for s in self.sequence:
                            if s =='a':
                                if hasattr(self.spectrometer, 'shutter'):
                                    self.spectrometer.start_acquisition()
                                for m in range(self.spectra_avg):  # take several spectra for each acquistion
                                    self.spec = np.array(self.spectrometer.get_intensities())
                                    self.sendSpectrum.emit(self.wls, self.spec)
                                    print(time.strftime('%H:%M:%S') + ' Spectrum acquired')
                                if hasattr(self.spectrometer, 'shutter'):
                                    self.spectrometer.stop_acquisition()
                            elif s[0:3] == 'int':
                                try:
                                    value = float(s[4:])
                                    self.sendParameter.emit('int_time', value)
                                    print(time.strftime('%H:%M:%S') + f' Integration time set to {value}')
                                    time.sleep(3)
                                except ValueError:
                                    print(f'WARNING, unexpected {s} argument')
                            elif s[0] == 'f':
                                filter_number = s[1]
                                try:
                                    value = float(s[3:])
                                    filter_string = 'filter_wheel_' + filter_number
                                    self.sendParameter.emit(filter_string, value)
                                    print(time.strftime('%H:%M:%S') + f' {filter_string} set to {value}')
                                    time.sleep(7)
                                except ValueError:
                                    print(f'WARNING, unexpected {s} argument')
                            elif s[0] == 'l':
                                try:
                                    value = float(s[1:])
                                    self.sendParameter.emit('laser_diode', value)
                                    print(time.strftime('%H:%M:%S') + f' Laser diode set to {value}')
                                    time.sleep(3)
                                except ValueError:
                                    print(f'WARNING, unexpected {s} argument')
                            else:
                                print(f'Unknown sequence string: {s}')
                        progress = n / len(self.T_series) * 100
                        self.sendProgress.emit(progress)
                        if self.terminate:
                            self.sendProgress.emit(100)

                    else:
                        if not self.two_sources: # case of one single source
                            if hasattr(self.spectrometer, 'shutter'):
                                self.spectrometer.start_acquisition()
                            for m in range(self.spectra_avg): # take several spectra for each acquistion
                                self.spec = np.array(self.spectrometer.get_intensities())
                                self.sendSpectrum.emit(self.wls, self.spec)
                                print(time.strftime('%H:%M:%S') + ' Spectrum acquired')
                            if hasattr(self.spectrometer, 'shutter'):
                                self.spectrometer.stop_acquisition()

                            progress = n / len(self.T_series) * 100
                            self.sendProgress.emit(progress)

                        else: # case of two sources (Orpheus and WL)
                            if not self.power_dep: # power INdependent case
                                self.sendParameter.emit('int_time', self.int_time_orpheus)
                                self.sendParameter.emit('shutter', 100)  # open Orpheus shutter
                                time.sleep(2)
                                for m in range(self.spectra_avg):
                                    if hasattr(self.spectrometer, 'shutter'):
                                        self.spectrometer.start_acquisition()
                                    self.spec = np.array(self.spectrometer.get_intensities())
                                    self.sendSpectrum.emit(self.wls, self.spec)
                                    if hasattr(self.spectrometer, 'shutter'):
                                        self.spectrometer.stop_acquisition()
                                    print(time.strftime('%H:%M:%S') + ' PL Spectrum acquired')

                                self.sendParameter.emit('int_time', self.int_time_WL)
                                self.sendParameter.emit('shutter', 0)  # close Orpheus shutter
                                time.sleep(2)
                            else: # power dependent case, currently NOT IMPLEMENTED (filter wheel missing)
                                for k in range(len(self.int_times)):
                                    if not self.terminate:
                                        #self.sendParameter.emit('int_time', self.int_times[k])
                                        # set intensity filter
                                        #self.sendParameter.emit('filter_wheel', self.filter_ard_pos[k])
                                        #self.sendParameter.emit('filter_pos', self.filter_thor_pos[k])
                                        # trigger spectrometer to settle to new int time
                                        if hasattr(self.spectrometer, 'shutter'):
                                            self.spectrometer.start_acquisition()
                                        if not self.int_time_orpheus == self.int_times[k]:
                                            print(time.strftime('%H:%M:%S') + ' Int time changed, trigger spectrometer and '
                                                                              'wait to stabilize changes')
                                            self.spectrometer.get_intensities()
                                            time.sleep(2)
                                        self.int_time_orpheus = self.int_times[k]
                                        waittime = 1 + self.int_times[k] / 1000
                                        if waittime < 2:
                                            waittime = 2
                                        time.sleep(waittime)
                                        #self.sendParameter.emit('shutter1', 100)  # open Orpheus shutter
                                        #time.sleep(2)
                                        for m in range(self.spectra_avg):
                                            self.spec = np.array(self.spectrometer.get_intensities())
                                            self.sendSpectrum.emit(self.wls, self.spec)
                                            print(time.strftime('%H:%M:%S') + ' PL Spectrum acquired')
                                        #self.sendParameter.emit('shutter1', 0)  # close Orpheus shutter
                                        #time.sleep(2)
                                        if hasattr(self.spectrometer, 'shutter'):
                                            self.spectrometer.stop_acquisition()
                                self.sendParameter.emit('int_time', self.int_time_WL)

                            # take WL measurements
                            self.sendParameter.emit('filter_wheel_1', 0)  # open WL shutter
                            time.sleep(2)
                            self.sendParameter.emit('shutter', 0)  # close Orpheus shutter again

                            if hasattr(self.spectrometer, 'shutter'):
                                self.spectrometer.start_acquisition()
                            for m in range(self.spectra_avg): # take several WL measurements
                                self.spec = np.array(self.spectrometer.get_intensities())
                                self.sendSpectrum.emit(self.wls, self.spec)
                                print(time.strftime('%H:%M:%S') + ' WL Spectrum acquired')
                            if hasattr(self.spectrometer, 'shutter'):
                                self.spectrometer.stop_acquisition()
                            progress = n / len(self.T_series) * 100
                            self.sendProgress.emit(progress)
                            self.sendParameter.emit('filter_wheel_1', 100)  # close WL shutter
                            time.sleep(2)
                            if self.terminate:
                                self.sendProgress.emit(100)

        self.sendProgress.emit(100)
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

class AcquireSpectrum(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, parameter, start_wl, stop_wl):
        super(AcquireSpectrum, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = np.array([])  # preallocate wls array
        self.spec = np.empty((252, 0)) # preallocate spec array
        self.terminate = False
        self.acquire_measurement = True
        self.start_wl = start_wl
        self.end_wl = stop_wl
        self.nb_of_spectra = int(np.ceil((self.end_wl - self.start_wl) / 50) + 1)       # Overestimates the number of individual spectra needed to cover the desired wl range (the 50 comes from the fact that 50 nm is around 200 points and the from each spectra 200 points are kept for the stitching / the + 1 ensures that the full wl range is included in the measurement)
        self.speclength = (self.spectrometer.spec_length[0], 200 * self.nb_of_spectra)  # Definition of the spec_length of the stitched spectrum that will be sent to DataHandling (200 is the number of points for each individual spectra that is kept when stitching them together)

    def run(self):
        print(self.spectrometer.parameter_dict['start_wl'])
        if not self.terminate:
            self.sendProgress.emit(50)
            nb_iter = 0
            while nb_iter < self.nb_of_spectra:
                # move grating to select wavelength range
                if nb_iter == 0:                         # First iteration of the while loop
                    center_wl = self.start_wl + 25       # Adjust the center wl 25 nm after the starting wavelength position
                else:                                    # Subsequent iterations of the while loop
                    center_wl = self.wls[-1] + 25        # Adjust the center wl 25 nm after the starting wavelength position

                self.sendParameter.emit('center_wl', center_wl)    # Send signal to move the grating
                time.sleep(5)                                      # Wait to ensure the grating is in position before taking the next spectra

                # acquire spectrum
                if hasattr(self.spectrometer, 'shutter'):
                    self.spectrometer.start_acquisition()
                new_wls = np.array(self.spectrometer.get_wavelength())    # Get wavelength range of the spectrometer for the new grating position
                new_spec = np.array(self.spectrometer.get_intensities())  # Get the spectrum for the new grating position
                mid_idx = len(new_wls) // 2 # Find the index of the middle of the wavelength range
                self.wls = np.concatenate((self.wls, new_wls[mid_idx-100:mid_idx+100]), axis=0)   # Concatenate the center 200 points of the new wavelengths to the self.wls array
                self.spec = np.concatenate((self.spec, new_spec[:, mid_idx-100:mid_idx+100]), axis = 1)  # Concatenate the center 200 points of the new spectrum to the self.spec array
                if hasattr(self.spectrometer, 'shutter'):
                    self.spectrometer.stop_acquisition()

                # Add 1 to the iteration counter
                nb_iter += 1

            # Send signals to DataHandling
            self.sendSpectrum.emit(np.array(self.wls), np.array(self.spec))
            self.sendProgress.emit(100)

class PowerSeriesMeasurement(QtCore.QThread):
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, parameter, filter_select,spectra_avg, filter_pos):
        super(PowerSeriesMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.cryostat = devices['cryostat']
        self.terminate = False
        self.spectra_avg = spectra_avg
        if filter_select == 1:
            self.filter_wheel = 'filter_wheel_1'
        elif filter_select == 2:
            self.filter_wheel = 'filter_wheel_2'
        elif filter_select == 3:
            self.filter_wheel = 'filter_wheel_3'
        else:
            print('WARNING. Filter wheel selection not valid')
        self.filter_ard_pos = []
        try:
            for s in re.split(',', filter_pos):
                self.filter_ard_pos = np.append(self.filter_ard_pos, int(s))
        except ValueError:
            print('WARNING: Assigning filter pos did not work')

    def run(self):
        print(time.strftime('%H:%M:%S') + ' Run Power Series Measurement')
        if not self.terminate:

            # initialize power dependent measurement
            self.sendProgress.emit(1)
            self.wls = np.array(self.spectrometer.get_wavelength())
            n = 0

            # loop over filter positions
            for filter_pos in self.filter_ard_pos:
                n = n + 1
                if not self.terminate:
                    self.sendParameter.emit(self.filter_wheel, filter_pos)
                    print(time.strftime('%H:%M:%S') + f' Filter set to {filter_pos} degrees')
                    time.sleep(2)

                    # measure
                    if hasattr(self.spectrometer, 'shutter'):
                        self.spectrometer.start_acquisition()
                    for m in range(self.spectra_avg):  # take several spectra for each acquistion
                        if not self.terminate:
                            spec = np.array(self.spectrometer.get_intensities())
                            self.sendSpectrum.emit(self.wls, spec)
                    if hasattr(self.spectrometer, 'shutter'):
                        self.spectrometer.stop_acquisition()

                    # send progress
                    progress = n / len(self.filter_ard_pos) * 100
                    self.sendProgress.emit(progress)

             # Return to initial filter pos
            self.sendParameter.emit(self.filter_wheel, self.filter_ard_pos[0])

            # Indicate that measurement is finished
            self.sendProgress.emit(100)
            print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

class DelayStageMeasurement(QtCore.QThread):
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)  # Final averaged image (e.g., A_opt)
    sendProgress = QtCore.pyqtSignal(float)
    sendSave = QtCore.pyqtSignal(str, str)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, delay_stage_scan_lineEdit,t_axis_value):
        super(DelayStageMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        line_components = [float(x) for x in re.split(':', delay_stage_scan_lineEdit)]
        self.delay_stage_scan_array =  np.arange(line_components[0], line_components[2] + line_components[1], line_components[1])
        if t_axis_value ==1:
            self.scan_axis = 'tau'
        elif t_axis_value ==2:
            self.scan_axis = 'T_pop'
        elif t_axis_value ==3:
            self.scan_axis = 't'
        elif t_axis_value ==4:
            self.scan_axis = 'target_position'
        elif t_axis_value == 5:
            self.scan_axis = 'TB_target_delay'
        print(f'Measure delay stage scan at axis {self.scan_axis} following delays:', self.delay_stage_scan_array)
        self.terminate = False

    def run(self):
        self.wls = np.array(self.spectrometer.get_wavelength())
        for i,t_value in enumerate(self.delay_stage_scan_array):
            if not self.terminate:  # check whether stopping measurement is called
                self.sendProgress.emit(i/len(self.delay_stage_scan_array)*100)
                self.sendParameter.emit(self.scan_axis, t_value)
                #time.sleep(0.5) # no feedback on when SCMP is set.
                self.spec = np.array(self.spectrometer.get_intensities())
                self.sendSpectrum.emit(self.wls, self.spec)
                print(time.strftime('%H:%M:%S') + f' Spectrum acquired for {self.scan_axis}= {t_value} fs')

        self.sendProgress.emit(100)
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

class ChirpMeasurement(QtCore.QThread):
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)  # Final averaged image (e.g., A_opt)
    sendProgress = QtCore.pyqtSignal(float)
    sendSave = QtCore.pyqtSignal(str, str)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, chirp_scan_lineEdit,avg_value):
        super(ChirpMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.Bigfoot = devices['bigfoot']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        line_components = [float(x) for x in re.split(':', chirp_scan_lineEdit)]
        self.scmp_array =  np.arange(line_components[0], line_components[2] + line_components[1], line_components[1])
        self.avg_value = int(avg_value)
        print('Measure chirp scan with following SCMP positions:', self.scmp_array)
        self.terminate = False

    def run(self):
        self.wls = np.array(self.spectrometer.get_wavelength())
        for i,scmp_value in enumerate(self.scmp_array):
            if not self.terminate:  # check whether stopping measurement is called
                self.sendProgress.emit(i/len(self.scmp_array)*100)
                print(time.strftime('%H:%M:%S') + f' Move SCMP to {scmp_value} um')
                self.sendParameter.emit('scmp', scmp_value)
                time.sleep(0.5) # no feedback on when SCMP is set.
                for j in range(self.avg_value):
                    self.spec = np.array(self.spectrometer.get_intensities())
                    self.sendSpectrum.emit(self.wls, self.spec)
                    print(time.strftime('%H:%M:%S') + f' Spectrum acquired for scmp= {scmp_value} um')

        self.sendProgress.emit(100)
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')


class CompressorMeasurement(QtCore.QThread):
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)  # Final averaged image (e.g., A_opt)
    sendProgress = QtCore.pyqtSignal(float)
    sendSave = QtCore.pyqtSignal(str, str)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, compr_scan_lineEdit,avg_value):
        super(CompressorMeasurement, self).__init__()
        self.spectrometer = devices['spectrometer']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        line_components = [float(x) for x in re.split(':', compr_scan_lineEdit)]
        self.compr_array =  np.arange(line_components[0], line_components[2] + line_components[1], line_components[1])
        self.avg_value = int(avg_value)
        print('Measure chirp scan with following compressor positions:', self.compr_array)
        self.terminate = False

    def run(self):
        self.wls = np.array(self.spectrometer.get_wavelength())
        for i,compr_value in enumerate(self.compr_array):
            if not self.terminate:  # check whether stopping measurement is called
                self.sendProgress.emit(i/len(self.compr_array)*100)
                print(time.strftime('%H:%M:%S') + f' Move compressor to {compr_value} um')
                self.sendParameter.emit('Motor_1', compr_value/1E3) # transform to mm
                time.sleep(2) # no feedback on when Motor is set.
                for j in range(self.avg_value):
                    self.spec = np.array(self.spectrometer.get_intensities())
                    self.sendSpectrum.emit(self.wls, self.spec)
                    print(time.strftime('%H:%M:%S') + f' Spectrum acquired for compressor= {compr_value} um')

        self.sendProgress.emit(100)
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

# Class containing usefull functions for the different THz acquisition measurements (linear, pump-probe, etc.)
class THzFunctionToolbox:

    @staticmethod
    def BasicParameterStorage(self, devices, plot_widget, THz_start_step_stop, scan_speed, continuous_checkbox, averaging, measurement_type, imaging_checkbox, Pump_probe_start_step_stop=None):
        """
        Purpose: Stores input values of the different THz measurements in self
        
        Input:
            - Devices: Devices used for the measurement 
            - plot_widget: Plot widget used for plotting the results of THz measurements
            - THz_start_step_stop: String containing the starting and ending position of the THz translation scan as well as its step size
            - scan_speed: Speed of the THz translation scan
            - continuous_checkbox: Indicates if the scan of the THz translation stage is continuous or done with steps
            - averaging: Number of scans of the THz translation stage averaged for each THz measurement (for pump-probe measurements, it is the number of scanned averaged at each pump-probe delay)
            - measurement_type: Indicates if it is a linear or a pump-probe measurment (or any other type added in the future)
            - Pump_probe_start_step_stop: String containing the starting and ending position of the pump-probe translation scan as well as its step size
        
        Output: No output, all the values are stored in self
        """
        
        self.tstage = devices['tstage']
        self.lock_in = devices['lock_in']
        self.spectrometer = devices.get('spectrometer')
        self.scan_speed = scan_speed
        self.averageing_nb = averaging
        self.plot_widget = plot_widget
        line_components = [float(x) for x in re.split(':', THz_start_step_stop)]
        self.THz_initial_pos = line_components[0]
        self.THz_scan_resolution = abs(line_components[1])
        self.THz_final_pos = line_components[2]
        scan_direction = -1 if self.THz_final_pos < self.THz_initial_pos else 1
        scan_step = scan_direction * self.THz_scan_resolution
        self.THz_scan_array = np.arange(self.THz_initial_pos, self.THz_final_pos + scan_step, scan_step)
        self.measurement_type = measurement_type
        self.scan_lenght = abs(self.THz_final_pos - self.THz_initial_pos)
        self.imaging = imaging_checkbox
        if continuous_checkbox: # checked means continuous
            self.burst_duration = self.scan_lenght / self.scan_speed
            self.scan_type = 'Continuous'
            self.spec_length = int(self.burst_duration * 429.2 - 1)
        else:
            self.scan_type = 'Step'
            self.burst_duration = 0.1
            self.spec_length = np.ceil(self.scan_lenght / self.THz_scan_resolution).astype(int)
            self.THz_scan_array = self.THz_scan_array[:self.spec_length]
        if Pump_probe_start_step_stop is not None:
            line_components = [float(x) for x in re.split(':', Pump_probe_start_step_stop)]
            self.PumpProbe_initial_pos = line_components[0]
            self.PumpProbe_scan_resolution = line_components[1]
            self.PumpProbe_final_pos = line_components[2]
            self.PumpProbe_scan_array =  np.arange(line_components[0], line_components[2] + line_components[1], line_components[1])

    @staticmethod
    def Plotter_acquire(self, clockbase, sample_nodes, daq_module):
        """
        Purpose: Acquire data from the lock-in while the delay stage is moving
        
        Input:
            - clockbase: Lock-in clockbase in Hz, used to read the acquired data
            - sample_nodes: Lock-in DAQ node paths subscribed to by the DAQ module
            - daq_module: Configured lock-in DAQ module used to acquire and read the data
        
        Output:
            - result: An array containing the acquired data
        """

        self.is_running = True
        self.clockbase = clockbase

        daq_module.execute()
        start_time = time.time()
        while not daq_module.raw_module.finished():
            if getattr(self, 'terminate', False):
                return np.array([])
            # Calculate scan progress
            if self.scan_type == 'Continuous':
                elapsed_time = time.time() - start_time
                scan_frac = (self.scan_number - 1) / self.averageing_nb
                progress = 100 * min(self.scan_number / self.averageing_nb, scan_frac + elapsed_time/(self.burst_duration * self.averageing_nb))
            if self.scan_type == 'Step':
                progress = 100 * self.scan_number * (self.acquisition_number+1) / (self.spec_length * self.averageing_nb)
            if self.measurement_type == 'Pump-Probe':
                progress = progress / len(self.PumpProbe_scan_array) + 100 * self.PumpProbe_scan_number / len(self.PumpProbe_scan_array)
            time.sleep(0.1)

            # Display scan progress
            self.sendProgress.emit(progress)
            
        # Read results and plot them
        data_sets = daq_module.read(raw=False, clk_rate=self.clockbase)

        # Extract DAQResult objects (taking the first element [0] of the list)
        data_input1 = data_sets[sample_nodes[0]][0].value[0]
        data_input2 = data_sets[sample_nodes[1]][0].value[0]

        if self.scan_type == 'Continuous':
            # Substract the data coming from sample_node[0] from the data coming from sample_node[1] (individual inputs of the lock-in/the balanced detector)
            result = data_input2 - data_input1
        if self.scan_type == 'Step':
            # Avrage the data over the measurement window
            mean_input1 = np.mean(data_input1)
            mean_input2 = np.mean(data_input2)

            # Substract the data coming from sample_node[0] from the data coming from sample_node[1] (individual inputs of the lock-in/the balanced detector)
            result = mean_input2 - mean_input1
        return result

    @staticmethod
    def single_scan(self):
        """
        Purpose: Run one THz translation stage scan and acquire the corresponding lock-in voltages
        
        Input:
            - imaging: If True, acquire Heliotis images at each step; otherwise acquire lock-in voltages
        
        Output:
            - position: Array of positions over which the scan took place
            - voltages: Lock-in values, or a stack of Heliotis images when imaging is enabled
        """

        # Check if imaging is requested and validate the scan type and spectrometer capabilities
        if self.imaging:
            if self.scan_type != 'Step':
                raise ValueError('THz imaging can only be performed in step mode')
        
        # Initialize the scan
        print('Moving to initial position')
        self.sendParameter.emit('THz stage speed', 10)                             # Set speed to a fast value (10 mm/s) for moving to the initial position
        self.sendParameter.emit('THz stage target position', self.THz_initial_pos) # Move the stage to the initial position
        current_position = self.tstage.parameter_dict['THz stage position']        # Get current position from parameter dict
        while not current_position == self.THz_initial_pos:                        # Wait until initial position is reached
            time.sleep(0.1)                                                        # Wait for 100 ms before checking the position again to not overload the THz stage
            current_position = self.tstage.parameter_dict['THz stage position']    # Get current position from parameter dict
        self.sendParameter.emit('THz stage speed', self.scan_speed)                # Set speed to the user defined value for the scan

        # Perform the scan and acquire data
        print('Starting scan')

        # Setup the lock-in for data acquisition if not imagning
        if not self.imaging:
            clockbase, nodes, module = self.lock_in.DAQ_setup(self.burst_duration, self.spec_length)  # Configure UHF for burst acquisition with the defined burst duration and sampling rate

        # Perform the continuous scan if it has been selected
        if self.scan_type == 'Continuous':
            self.sendParameter.emit('THz stage target position',self.THz_final_pos)          # Move the stage to the final position
            voltages = THzFunctionToolbox.Plotter_acquire(self, clockbase, nodes, module)    # Start UHF data acquisition during the scan
            positions = np.linspace(self.THz_initial_pos, self.THz_final_pos, len(voltages)) # Create a list of positions associated with the voltages

        # Perform the step scan if it has been selected
        if self.scan_type == 'Step':
            # Initialize lists to store position and voltage data 
            positions = np.zeros(self.spec_length) # Initialize an array to store positions
            if self.imaging:                            # Initialize a list to store images if imaging is enabled
                images = []
            else:                                  # Initialize an array to store voltages if imaging is not enabled
                voltages = np.zeros(self.spec_length)

            # Scanning loop: Move the stage to each target position, wait for the system to settle, measure the exact position, and acquire data
            for i in range(self.spec_length):
                if not self.terminate:
                    self.acquisition_number = i
                    self.sendParameter.emit('THz stage target position',self.THz_scan_array[i])  # Move the stage to ith target position
                    time.sleep(self.lock_in.time_constant * 3)                                   # Wait for the filter of the lock-in to settle
                    positions[i] = self.tstage.parameter_dict['THz stage position']              # Measure the exact position of the stage
                    if not self.imaging:
                        voltages[i] = THzFunctionToolbox.Plotter_acquire(self, clockbase, nodes, module) # Acquire the voltage with the UHF lock-in
                    else:
                        image = np.asarray(self.spectrometer.get_THz_intensities())                                        # Acquire the image from the Heliotis
                        images.append(image)                                                                               # Append the imgage to images
                        self.sendProgress.emit(100 * self.scan_number * (i + 1) / (self.spec_length * self.averageing_nb)) # Update the progress bar
                    
                    # Emit the acquired data to be plotted in real-time
                    if self.imaging:
                        self.plotDataSignal.emit(positions[i:i + 1].copy(), image[np.newaxis, ...], False)
                    elif self.measurement_type == 'Linear':
                        self.plotDataSignal.emit(positions[:i + 1].copy(), voltages[:i + 1].copy(), False)
                    elif self.measurement_type == 'Pump-Probe':
                        self.plotDataSignal.emit(positions[:i + 1].copy(), voltages[:i + 1].copy(), self.PumpProbe_scan_number, False)
        
        # Return the acquired data
            if self.imaging:
                return positions, np.stack(images, axis=0)
        return positions, voltages

    @staticmethod
    def position_to_time(self, pos, inv=False):
        """
        Purpose: Convert a position array in mm to a time array is ps

        Inputs:
            pos: position array in mm
        
        Outputs:
            time_array: time array in ps
        """
        
        positions_m = pos * 1e-3                                    # Convert positions from mm to m
        absolute_time_delays = 2.0 * positions_m / 299792458 * 1e12 # Convert positions to time (ps) (factor of 2 accounts for round trip of light)
        if inv == False:
            time_array = absolute_time_delays - absolute_time_delays[0] # Starts the time array at 0
        else:
            time_array = absolute_time_delays - absolute_time_delays[-1] # Starts the time array at 0
        return time_array

# Class used to perform linear THz measurments
class THzLinearMeasurement(QtCore.QThread):
    # Define used signals
    sendProgress = QtCore.pyqtSignal(float)
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendParameter = QtCore.pyqtSignal(str, float)
    plotDataSignal = QtCore.pyqtSignal(np.ndarray, np.ndarray, bool)    # Internal signal (To make sure Qt widgets is accessed from the GUI thread)

    def __init__(self, devices, plot_widget, start_step_stop, scan_speed, continuous_checkbox, imaging_checkbox, averaging):
        super(THzLinearMeasurement, self).__init__()

        self.terminate = False

        # Store parameters
        THzFunctionToolbox.BasicParameterStorage(self, devices, plot_widget, start_step_stop, scan_speed, continuous_checkbox, averaging, 'Linear', imaging_checkbox)

        # Connect the plot functions to the plotData signal
        if self.imaging == False:
            self.plotDataSignal.connect(self.plot_linear_THz_data)
        else:
            self.plotDataSignal.connect(self.plot_THz_imaging_data)

    def run(self):
        """
        Purpose: Run the linear THz measurement
        
        Input: No input except for self where all the information is
        
        Output: No formal output (the data is emitted to be plotted and saved)
        """
        p_sets = []               # Initialize a list of position arrays
        v_sets = []               # Initialize a list of voltage arrays
        self.sendProgress.emit(0) # Emit the current progress which is 0%
        for i in range(self.averageing_nb):  # Performs the scan(s)
            if not self.terminate:
                self.scan_number = i + 1
                positions, voltages = THzFunctionToolbox.single_scan(self)
                p_sets.append(positions)
                v_sets.append(voltages)
        if not self.terminate:
            if self.averageing_nb == 1:  # If no averaging, emit the data
                self.plotDataSignal.emit(positions, voltages, True)
            else:   # If there is averaging, calculate the averages and emit the result
                t_mean = np.mean(p_sets, axis=0, keepdims=True)
                X_mean = np.mean(v_sets, axis=0, keepdims=True)
                self.plotDataSignal.emit(t_mean[0], X_mean[0], True)
        self.sendProgress.emit(100)

    def plot_linear_THz_data(self, pos, voltages, save_data):
        """
        Purpose: Plot the result of the linear THz measurement
        
        Inputs:
            - pos: Array of THz positions over which the scan took place
            - voltages: Image stack with shape (positions, camera height, camera width)
            - save_data: Signal flag indicating that the scan is complete

        Output: There is no actual output (data is plotted and sent to dataHandling for saving)
        """
        
        # Conversion of positions to time
        time_array = THzFunctionToolbox.position_to_time(self, pos, inv = True)
        if len(time_array) > 1 and time_array[0] > time_array[-1]:
            time_array = time_array[::-1]

        # Plot in the provided plot widget
        self.plot_widget.clear()
        self.plot_widget.plot(time_array, voltages * 1e6, pen='b', linewidth=0.5, label='Vertical')
        self.plot_widget.setLabel('bottom', 'Time (ps)')
        self.plot_widget.setLabel('left', 'Amplitude R (µV)')
        self.plot_widget.addLegend()

        if save_data:
            # Send the final data to DataHandling for saving
            time_attrs = np.array([time_array[0], time_array[-1], len(time_array)])
            self.sendSpectrum.emit(time_attrs, (voltages * 1e6).reshape(1, -1))

    def plot_THz_imaging_data(self, pos, voltages, save_data):
        """
        Purpose: Display the latest Heliotis frame from a stepped THz imaging scan.
        
        Inputs:
            - pos: Array of the positions over which the scan took place
            - voltages: Voltage measured during the scan
            - save_data: Whether to send the result to DataHandling for saving

        Output: Displays the latest camera frame and retains the full image stack and delay axis on self.
        """
        
        image_stack = np.asarray(voltages)  # Convert the list of images to a numpy array with shape (positions, camera height, camera width)

        # Conversion of positions to time
        time_array = THzFunctionToolbox.position_to_time(self, self.THz_scan_array, inv = True)
        if len(time_array) > 1 and time_array[0] > time_array[-1]:
            time_array = time_array[::-1]
            image_stack = image_stack[::-1]

        if not hasattr(self, 'linear_image'):
            self.linear_image = pg.ImageItem(axisOrder='row-major')
            self.linear_image.setColorMap(pg.colormap.get('viridis'))
            self.plot_widget.clear()
            self.plot_widget.addItem(self.linear_image)
            self.plot_widget.setLabel('bottom', 'Camera pixel (x)')
            self.plot_widget.setLabel('left', 'Camera pixel (y)')

        self.linear_image_positions = time_array.copy()
        self.linear_image_data = image_stack.copy()
        self.linear_image.setImage(self.linear_image_data[-1], autoLevels=True)

        if save_data:
            pixel_axis = np.arange(1, image_stack.shape[-1] + 1)
            for image in self.linear_image_data:
                self.sendSpectrum.emit(pixel_axis, image)

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

# Class used to perform pump-probe THz measurements
class THzPumpProbeMeasurement(QtCore.QThread):
    # Define used signals
    sendProgress = QtCore.pyqtSignal(float)
    sendSpectrum = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendParameter = QtCore.pyqtSignal(str, float)
    plotDataSignal = QtCore.pyqtSignal(np.ndarray, np.ndarray, int, bool)    # Internal signal (To make sure Qt widgets is accessed from the GUI thread)

    def __init__(self, devices, plot_widget, THz_start_step_stop, scan_speed, continuous_checkbox, averaging, Pump_probe_start_step_stop):
        super(THzPumpProbeMeasurement, self).__init__()

        # Store parameters
        THzFunctionToolbox.BasicParameterStorage(self, devices, plot_widget, THz_start_step_stop, scan_speed, continuous_checkbox, averaging, 'Pump-Probe', Pump_probe_start_step_stop)
        
        # Connect the plot_PumpProbe_THz_data function to the plotData signal
        self.plotDataSignal.connect(self.plot_PumpProbe_THz_data)

    def run(self):
        """
        Purpose: Run the pump-probe THz measurement
        
        Input: No input except for self where all the information is
        
        Output: No formal output (the data is emitted to be plotted and saved)
        """

        # Initialize the measurement
        self.sendProgress.emit(0)                              # Emit the current progress which is 0%
        self.sendParameter.emit('Pump-probe stage speed', 10)  # Set movement speed of the pump-probe stage to a fast value (10 mm/s)
        positions_array = []  # Initialize the list of position arrays
        voltages_array = []   # Initialize the list of voltage arrays
        for pump_probe_index in range(len(self.PumpProbe_scan_array)):   # Scan over the pump-probe delay
            # Position the pump-probe stage
            self.PumpProbe_scan_number = pump_probe_index                                    # Save the current pump probe index in self
            pump_probe_position = float(self.PumpProbe_scan_array[pump_probe_index])         # Find the ith position of the pump-probe stage in the scan
            self.sendParameter.emit('Pump-probe stage target position', pump_probe_position) # Move the pump-probe stage to its ith position
            time.sleep(0.5)                                                                  # Wait for the pump-probe stage to reach its target position

            # Run the THz scan for the current pump-probe stage position
            p_sets = []  # Initialize a list of position arrays
            v_sets = []  # Initialize a list of voltage arrays
            for average_index in range(self.averageing_nb):  # Performs the scans
                self.scan_number = average_index + 1         # Increment the scan_number
                positions, voltages = THzFunctionToolbox.single_scan(self)  # Run the single scan function
                p_sets.append(positions)
                v_sets.append(voltages)
            if self.averageing_nb == 1:  # If there is no averaging, append the position and voltage arrays with the obtained positions and voltages from single_scan
                positions_array.append(positions)
                voltages_array.append(voltages)
                self.plotDataSignal.emit(positions, voltages, pump_probe_index, True)
            else:   # If there is averaging, append the position and voltage arrays with an average of the obtained positions and voltages from the multiple single_scan taken
                t_mean = np.mean(p_sets, axis=0, keepdims=True)
                X_mean = np.mean(v_sets, axis=0, keepdims=True)
                positions_array.append(t_mean[0])
                voltages_array.append(X_mean[0])
                self.plotDataSignal.emit(t_mean[0], X_mean[0], pump_probe_index, True)
        self.sendProgress.emit(100) # Send 100% progress when the scan is completed

    def plot_PumpProbe_THz_data(self, pos, voltages, pump_probe_index, save_data):
        """
        Purpose: Plot the result of the pump-probe THz measurement
        
        Inputs:
            - pos: Array of the positions over which the scan took place
            - voltages: Voltage measured during the scan
            - pump_probe_index: Zero-based index of the current pump-probe scan position
            - save_data: Whether to send the completed scan to DataHandling for saving

        Output: There is no actual output (data is plotted and sent to dataHandling for saving)
        """
        
        # Create an array containing all the positions of the THz delay line
        if self.scan_type == 'Step':
            THz_scan_positions = self.THz_scan_array
        else:
            THz_scan_positions = np.linspace(self.THz_initial_pos, self.THz_final_pos, self.spec_length)

        # Convert the positions of the delay lines to time arrays
        THz_time_array = THzFunctionToolbox.position_to_time(self, THz_scan_positions, inv=True)
        pump_probe_delays = THzFunctionToolbox.position_to_time(self, self.PumpProbe_scan_array)

        # Initialization of the figure with a colorbar (the if is there so that it gets initialized only once in the begining)
        if not hasattr(self, 'pump_probe_image'):
            self.pump_probe_image_data = np.full((len(pump_probe_delays), len(THz_scan_positions)), np.nan)
            self.pump_probe_image = pg.ImageItem(axisOrder='row-major')
            self.pump_probe_image.setColorMap(pg.colormap.get('viridis'))
            self.plot_widget.clear()
            self.plot_widget.addItem(self.pump_probe_image)
            self.plot_widget.setLabel('bottom', 'THz delay (ps)')
            self.plot_widget.setLabel('left', 'Pump-probe delay (ps)')

        # Update the plot with the new data
        self.pump_probe_image_data[pump_probe_index, :len(voltages)] = voltages * 1e6               # Store the voltages in the new row corresponding to the current pump-probe delay
        finite_intensities = self.pump_probe_image_data[np.isfinite(self.pump_probe_image_data)] # Skips over the sections of the plot that haven't been measured yet that have NaN values
        level_min = float(np.min(finite_intensities))   # Sets the minimum level to scale the intensity
        level_max = float(np.max(finite_intensities))   # Sets the maximum level to scale the intensity
        self.pump_probe_image.setImage(self.pump_probe_image_data, autoLevels=False, levels=(level_min, level_max)) # Displays the plot with the new data

        # Map the image pixels to the THz and pump-probe delay ranges on the plot.
        self.pump_probe_image.setRect(QtCore.QRectF(THz_time_array[0], pump_probe_delays[0],
                        THz_time_array[-1] - THz_time_array[0], pump_probe_delays[-1] - pump_probe_delays[0]))

        # Creates and updates the color bar so its scale covers all the data present in the plot
        if not hasattr(self, 'pump_probe_colorbar'):
            self.pump_probe_colorbar = getattr(self.plot_widget, 'pump_probe_colorbar', None)
            if self.pump_probe_colorbar is None:
                self.pump_probe_colorbar = pg.ColorBarItem(values=(level_min, level_max), label='Intensity (µV)')
                self.plot_widget.pump_probe_colorbar = self.pump_probe_colorbar
                self.pump_probe_colorbar.setImageItem(self.pump_probe_image, insert_in=self.plot_widget.getPlotItem())
            else:
                self.pump_probe_colorbar.setImageItem(self.pump_probe_image)
                self.pump_probe_colorbar.setLevels((level_min, level_max), update_items=False)
        else:
            self.pump_probe_colorbar.setLevels((level_min, level_max), update_items=False)

        if save_data:
            # Send the completed data to DataHandling for saving
            time_attrs = np.array([THz_time_array[0], THz_time_array[-1], len(THz_time_array)])
            self.sendSpectrum.emit(time_attrs, (voltages * 1e6).reshape(1, -1))

    def stop(self):
        self.terminate = True

class THzFT:
    def __init__(self, plot_widget):
        self.plot_widget = plot_widget
        self.time_domain_data = None
        self.pump_probe_time_domain_data = None

    def calc_FFT(self, time_ps, signal, axis=-1):
        dt = time_ps[1] - time_ps[0]  # Calculate the time step
        n = signal.shape[axis]       # Get the number of samples
        fft_result = np.fft.fft(signal, axis=axis)  # Calculate the Fourier transform
        freq = np.fft.fftfreq(n, dt)  # Calculate the corresponding frequencies
        freq_shifted = np.fft.fftshift(freq)  # Shift the zero frequency component to the center
        fft_shifted = np.fft.fftshift(fft_result, axes=axis)  # Shift the Fourier transform result to match the shifted frequencies
        amplitudes = np.abs(fft_shifted)  # Get the amplitude of the Fourier transform
        return freq_shifted, amplitudes


    def run(self):
        plotted_data = self.plot_widget.listDataItems()
        image_items = [item for item in self.plot_widget.getPlotItem().items if isinstance(item, pg.ImageItem)]
        image = image_items[0] if image_items else None

        if len(plotted_data) == 0 and not image_items:  # Check if there is any data in the plot widget
            raise ValueError('Run a THz scan before calculating its Fourier transform.')
        
        elif len(plotted_data) == 1:  # Check if the plotted data is a result of a linear THz measurement (single scan)
            if (self.plot_widget.getPlotItem().getAxis('bottom').labelText == 'Frequency (THz)'  # Check if the plot is already in the frequency domain
                and self.time_domain_data is not None):
                # Restore the time domain plot using the stored time domain data
                time_ps, signal = self.time_domain_data
                self.plot_widget.clear()
                self.plot_widget.setLogMode(x=False, y=False)
                self.plot_widget.plot(time_ps, signal, pen='b', linewidth=0.5, label='Vertical')
                self.plot_widget.setLabel('bottom', 'Time (ps)')
                self.plot_widget.setLabel('left', 'Amplitude R (µV)')
                self.plot_widget.setXRange(time_ps[0], time_ps[-1])
                self.plot_widget.addLegend()
                self.time_domain_data = None
            
            else: # Plot the frequncy domain data from the time domain data in the displayed plot
                # Extract the data from the plot widget and format it for the Fourier transform
                time_ps, signal = plotted_data[0].getData()   # Get the data from the plot widget
                time_ps = np.asarray(time_ps, dtype=float)    # Convert the time array to a numpy array of floats
                signal = np.asarray(signal, dtype=float)      # Convert the signal array to a numpy array of floats

                # Calculate the Fourier transform of the signal
                freq, amplitudes = self.calc_FFT(time_ps, signal)

                # Plot the Fourier transform in the plot widget
                self.time_domain_data = (time_ps.copy(), signal.copy())
                self.plot_widget.clear()
                self.plot_widget.setLogMode(x=False, y=True)
                self.plot_widget.plot(freq, amplitudes, pen='b', linewidth=0.5, label='Fourier amplitude')
                self.plot_widget.setLabel('bottom', 'Frequency (THz)')
                self.plot_widget.setLabel('left', 'Amplitude (µV)')
                self.plot_widget.setXRange(0, 30)
                self.plot_widget.addLegend()
        
        elif image is not None:  # Check if the plotted data is a pump-probe THz measurement
            if self.plot_widget.getPlotItem().getAxis('bottom').labelText == 'Frequency (THz)':   # Check if the plot is already in the frequency domain
                # Restore the time domain data
                image_data, time_ps, pump_probe_delays = self.pump_probe_time_domain_data
                self.pump_probe_time_domain_data = None
                plot_data = image_data
                x_axis = time_ps
                bottom_label = 'THz delay (ps)'
                colorbar_label = 'Intensity (µV)'
            else:  # Convert the time domain data to the frequency domain
                image_data = np.asarray(image.image, dtype=float)
                first_point = image.mapToParent(QtCore.QPointF(0, 0))
                last_time_point = image.mapToParent(QtCore.QPointF(image.width() - 1, 0))
                last_delay_point = image.mapToParent(QtCore.QPointF(0, image.height() - 1))
                time_ps = np.linspace(first_point.x(), last_time_point.x(), image_data.shape[1])
                pump_probe_delays = np.linspace(first_point.y(), last_delay_point.y(), image_data.shape[0])
                self.pump_probe_time_domain_data = (image_data.copy(), time_ps.copy(), pump_probe_delays.copy())
                freq, amplitudes = self.calc_FFT(time_ps, image_data, axis=1)
                plot_data = amplitudes
                x_axis = freq
                bottom_label = 'Frequency (THz)'
                colorbar_label = 'Amplitude (µV)'

            # Replace the plotted data with the Fourier transform of the data and update the plot widget
            levels = (float(np.min(plot_data)), float(np.max(plot_data)))
            pump_probe_fft_image = pg.ImageItem(axisOrder='row-major')
            pump_probe_fft_image.setColorMap(pg.colormap.get('viridis'))
            pump_probe_fft_image.setImage(plot_data, autoLevels=False, levels=levels)
            self.plot_widget.clear()
            self.plot_widget.setLogMode(x=False, y=False)
            self.plot_widget.addItem(pump_probe_fft_image)
            self.plot_widget.setLabel('bottom', bottom_label)
            self.plot_widget.setLabel('left', 'Pump-probe delay (ps)')
            pump_probe_fft_image.setRect(QtCore.QRectF(x_axis[0], pump_probe_delays[0], x_axis[-1] - x_axis[0], 
                                                       pump_probe_delays[-1] - pump_probe_delays[0]))
            colorbar = getattr(self.plot_widget, 'pump_probe_colorbar', None)
            if colorbar is None:
                colorbar = pg.ColorBarItem(values=levels, label=colorbar_label)
                self.plot_widget.pump_probe_colorbar = colorbar
                colorbar.setImageItem(pump_probe_fft_image, insert_in=self.plot_widget.getPlotItem())
            else:
                colorbar.setImageItem(pump_probe_fft_image)
                colorbar.setLevels(levels, update_items=False)
                colorbar.getAxis('right').setLabel(colorbar_label)

# Measurement to continuously view spectra
class ViewDemodMeasurement(QtCore.QThread):
    # set used signal types, destination is set in main script
    sendPoll = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendClear = QtCore.pyqtSignal()

    def __init__(self, devices, parameter):
        super(ViewDemodMeasurement, self).__init__()
        self.lock_in = devices['lock-in']
        self.wls = []  # preallocate wls array
        self.spec = []  # preallocate spec array
        self.terminate = False

    def run(self):
        while not self.terminate:  # check whether stopping measurement is called
            t = time.time()
            self.sendProgress.emit(50)
            self.t_history, self.r_history = self.lock_in.get_demodulator_values()
            self.sendPoll.emit(self.t_history, self.r_history)
            time.sleep(0.1)
        # Finish measurement when loop is terminated
        print(time.strftime('%H:%M:%S') + ' Finished')
        self.sendProgress.emit(100)

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')

class ECPLMeasurement(QtCore.QThread):
    sendPoll = QtCore.pyqtSignal(np.ndarray, np.ndarray)
    sendProgress = QtCore.pyqtSignal(float)
    sendParameter = QtCore.pyqtSignal(str, float)

    def __init__(self, devices, ECPL_scan_lineEdit, ECPL_wait_time):
        super(ECPLMeasurement, self).__init__()
        self.lock_in = devices['lock-in']
        self.wait_time = ECPL_wait_time
        line_components = [float(x) for x in re.split(':', ECPL_scan_lineEdit)]
        self.delay_stage_scan_array =  np.arange(line_components[0], line_components[2] + line_components[1], line_components[1])
        print(f'Measure ECPL scan following delays:', self.delay_stage_scan_array)
        self.terminate = False

    def run(self):
        for i,t_value in enumerate(self.delay_stage_scan_array):
            if not self.terminate:  # check whether stopping measurement is called
                self.sendProgress.emit(i/len(self.delay_stage_scan_array)*100)
                self.sendParameter.emit('TB_target_delay', t_value)
                self.t_history, self.r_history = self.lock_in.get_demodulator_values()
                self.sendPoll.emit(self.t_history, self.r_history)
                time.sleep(self.wait_time)
                #time.sleep(0.5) # no feedback on when SCMP is set.
                print(time.strftime('%H:%M:%S') + f' Move to next delay: {t_value} ps')

        self.sendProgress.emit(100)
        print(time.strftime('%H:%M:%S') + ' Finished')
        return

    def stop(self):
        self.terminate = True
        print(time.strftime('%H:%M:%S') + ' Request Stop')
