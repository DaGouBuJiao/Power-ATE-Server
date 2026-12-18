"""Test blueprint composition; feature adapters live in test_routes."""
from .test_routes.common import bp as bp, _try_begin_test as _try_begin_test, _abort_begin as _abort_begin, _launch_test as _launch_test, _launch_recipe as _launch_recipe, invalid_test_parameters as invalid_test_parameters
from .test_routes.efficiency import api_run as api_run
from .test_routes import energy_efficiency as energy_efficiency
from .test_routes import harmonics as harmonics
from .test_routes.ripple import api_run_ripple as api_run_ripple
from .test_routes.dynamic import api_run_dynamic as api_run_dynamic
from .test_routes.aging import api_run_aging as api_run_aging
from .test_routes.protection import api_run_ocp as api_run_ocp, api_run_cpscan as api_run_cpscan
from .test_routes.waveforms import _parse_load_points as _parse_load_points, api_run_short as api_run_short, api_run_primary_vds as api_run_primary_vds, api_run_secondary_vds as api_run_secondary_vds, _run_vds_route as _run_vds_route, api_run_zvs as api_run_zvs, api_run_cs as api_run_cs
from .test_routes.recipes import api_run_freecombo as api_run_freecombo, api_recipe_default as api_recipe_default, api_run_recipe as api_run_recipe, _norm_recipe_config as _norm_recipe_config
from .test_routes.mock import api_mock as api_mock, _gen_placeholder_screenshot as _gen_placeholder_screenshot, api_mock_all as api_mock_all
from .test_routes.stop import api_stop as api_stop
from src.services.recipes import _fc_validate_steps as _fc_validate_steps, _FC_TEST_TYPES as _FC_TEST_TYPES, _FC_INSTRUMENTS as _FC_INSTRUMENTS
