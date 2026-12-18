"""Original MSO44 profile, programmer 077130516 / specification 077154605.

VXI-11 is explicit, using portmapper port 111 and logical device inst0. A socket
endpoint can be configured instead; the driver never enables a network service.
PT_OFF refers to DATA:START, unlike MDO3000's fixed zero offset. MSO44 record
length is a continuous 1k..31.25M range, with a 62.5M installed option.
"""
from src.instruments.oscilloscope.tektronix_mdo34 import TektronixMDO34


class TektronixMSO44(TektronixMDO34):
    MODEL = 'MSO44'
    DEVICE_ID = 'tek_mso44'
    DISPLAY_QUERY = 'DISplay:GLObal:CH%d:STATE?'
    PT_OFF_WINDOW_RELATIVE = True
    DEFAULT_TRANSPORT = 'vxi11'
    DEFAULT_PORT = 111
    _WF_DEPTH_LADDER = ('1K', '10K', '100K', '1M', '10M', '31.25M')
    # Transfer presets, not a claim that the continuous record range is a ladder.
    _WF_DEPTH_PTS = {'1K': 1000, '10K': 10000, '100K': 100000, '1M': 1000000,
                     '10M': 10000000, '31.25M': 31250000}
    _WF_BASE_MAX_POINTS = 31250000
    _WF_DEEP_MAX_POINTS = 62500000  # software fuse includes the documented option
    _WF_DEFAULT_DEPTH = 'FOLLOW'
    _WF_RESTORE_DEPTH = 'FOLLOW'

    def __init__(self, ip=None, port=111, timeout=5, transport='vxi11'):
        super().__init__(ip=ip, port=port, timeout=timeout, transport=transport)
        self._observed_record_points = 0

    @property
    def capabilities(self):
        result = super().capabilities
        # A panel record above the standard maximum is direct evidence that
        # those points exist. A photo/model name alone is not option detection.
        observed = self._observed_record_points
        maximum = max(self._WF_BASE_MAX_POINTS, min(observed, self._WF_DEEP_MAX_POINTS))
        points = sorted(set(result['supported_points']) | ({observed} if observed > self._WF_BASE_MAX_POINTS else set()))
        result.update({'supported_points': tuple(points), 'max_transfer_points': maximum,
                       'record_length_mode': 'range', 'record_min_points': 1000,
                       'record_step_points': 1, 'base_max_points': self._WF_BASE_MAX_POINTS,
                       'option_max_points': self._WF_DEEP_MAX_POINTS,
                       'option_capacity_observed': observed > self._WF_BASE_MAX_POINTS})
        return result

    def get_memory_depth(self):
        points = super().get_memory_depth()
        if points is not None:
            if not 1000 <= points <= self._WF_DEEP_MAX_POINTS:
                return None
            self._observed_record_points = points
        return points
