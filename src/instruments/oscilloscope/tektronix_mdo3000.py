"""MDO3024 diagnostic waveform profile (MDO3000 manual 077051007).

The shared RI16 transaction never changes acquisition, trigger, display or
record length. Only an explicitly configured TCP socket endpoint is used;
VXI-11 discovery and a VISA runtime are not silently substituted.
"""
from src.instruments.oscilloscope.tektronix_mdo34 import TektronixMDO34


class TektronixMDO3024(TektronixMDO34):
    MODEL = 'MDO3024'
    DEVICE_ID = 'tek_mdo3024'
    _WF_DEPTH_LADDER = ('1K', '10K', '100K', '1M', '5M', '10M')
    _WF_DEPTH_PTS = {'1K': 1000, '10K': 10000, '100K': 100000,
                     '1M': 1000000, '5M': 5000000, '10M': 10000000}
    _WF_DEEP_MAX_POINTS = 10000000
    _WF_DEFAULT_DEPTH = '10M'
    _WF_RESTORE_DEPTH = '10M'
