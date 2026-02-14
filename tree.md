# SDR Project Tree Structure
Generated: 2025-11-26

```
D:\AI-DEV\SDR
|   2025-11-25.md
|   2025-11-26.md
|   INDEX.md
|   portapack-h2.md
|
+---.claude
|       settings.local.json
|
+---archive
|   |   old.md
|   |
|   \---serial-gateway
|       |   gateway_service.py
|       |   README.md
|       |
|       +---docs
|       |       API_REFERENCE.md
|       |       GETTING_STARTED.md
|       |
|       \---examples
|               complete_workflow.py
|               rapid_app_switching.py
|               simple_connection.py
|
+---backups
|   \---sdr_backup_20251122_063602
|
\---claude-sdr-control
    |   check_adsb_filesize.py
    |   check_help.py
    |   debug_portapack.py
    |   fix_font_sizes.py
    |   gateway.log
    |   gateway_service.log
    |   gateway_tank.log
    |   live_aircraft_tracking.py
    |   monitor_serial_output.py
    |   overdracht02.md
    |   PORTAPACK-SERVICE-BUILD-PROMPT.md
    |   portapack_service.py
    |   README.md
    |   read_adsb_correct.py
    |   read_adsb_data.py
    |   read_adsb_logs.py
    |   read_tail_adsb.py
    |   requirements.txt
    |   sdr_control.py
    |   sdr_web_server.py
    |   SESSION-STATUS-2025-11-24-LOOKINGGLASS-STREAMING.md
    |   show_all_aircraft.py
    |   test_60sec_endurance.py
    |   test_aircraft_parser.py
    |   test_antenna_advisor.py
    |   test_antenna_caching.py
    |   test_app_switching.py
    |   test_aprs_correct.py
    |   test_aprs_exit.py
    |   test_aprs_only.py
    |   test_aprs_parser.py
    |   test_basic_serial.py
    |   test_button2.py
    |   test_caching_simple.py
    |   test_complete_workflow.py
    |   test_conflict_detection.py
    |   test_correct_file.py
    |   test_create_and_read.py
    |   test_custom_colors.js
    |   test_database_backup.py
    |   test_dual_frequency.py
    |   test_esc_key.py
    |   test_exit_to_menu.py
    |   test_fast_exit.py
    |   test_file_read_normal_mode.py
    |   test_font_scaling.html
    |   test_font_sizes.py
    |   test_frb_binary.py
    |   test_freeze_reproduction.py
    |   test_frequency_cycling.py
    |   test_frequency_hopping.py
    |   test_full_workflow.py
    |   test_gateway_1000mhz.py
    |   test_gateway_api.py
    |   test_gateway_direct_60s.py
    |   test_gradual.py
    |   test_help.py
    |   test_keyboard_navigation.py
    |   test_layout_preferences.js
    |   test_left_button.py
    |   test_line_endings.py
    |   test_live_screen.py
    |   test_multi_app_compromise.py
    |   test_portapack_service.py
    |   test_rapid_switching.py
    |   test_read_adsb_r.py
    |   test_rendering.html
    |   test_round_robin.py
    |   test_round_robin_phase2.py
    |   test_screenframe.py
    |   test_screen_reading.py
    |   test_serial_extended.py
    |   test_simple.py
    |   test_simple2.py
    |   test_single_command.py
    |   test_streaming_mode.py
    |   test_tank_stress.py
    |   test_telescopic_length.py
    |   test_tune_500mhz.py
    |   test_tx_safety.py
    |   TODO.md
    |   WEB-SERVER-README.md
    |   webserver.log
    |   webserver_new.log
    |
    +---apps
    |   +---adsb
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---aprs-rx
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---aprs-tx
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---btle-rx
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---looking-glass
    |   |       GATEWAY-INTEGRATION.md
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT-PHASE2.5.md
    |   |       SESSION-PROMPT-PHASE2.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---pocsag-tx
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---rds
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---recon
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---siggen
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---sonde
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   +---subghz
    |   |       ROADMAP.md
    |   |       SESSION-PROMPT.md
    |   |       TODO.md
    |   |
    |   \---weatherstation
    |           ROADMAP.md
    |           SESSION-PROMPT.md
    |           TODO.md
    |
    +---data
    |       sdr.db
    |       sdr.db-shm
    |       sdr.db-wal
    |       sdr_activity.db
    |
    +---examples
    |       basic_usage.py
    |
    +---infrastructure
    |       APP-DATA-ANALYSIS.md
    |       APP-DATA-MIGRATION.md
    |       ROADMAP.md
    |       SESSION-PROMPT.md
    |       TODO.md
    |
    +---logs
    |   |   ADSB.TXT
    |   |
    |   \---APRS
    |           APRS.TXT
    |           position_log_20251122_072936.csv
    |           position_log_20251122_074149.csv
    |           position_log_20251122_074955.csv
    |           position_log_20251122_075249.csv
    |           position_log_20251122_075320.csv
    |           position_log_20251122_080346.csv
    |           position_log_20251122_081006.csv
    |           position_log_20251122_081135.csv
    |           position_log_20251122_084327.csv
    |           position_log_20251122_084410.csv
    |           position_log_20251122_085529.csv
    |           position_log_20251122_085946.csv
    |           position_log_20251122_091133.csv
    |           position_log_20251122_091233.csv
    |           position_log_20251122_092016.csv
    |           position_log_20251122_092435.csv
    |           position_log_20251122_092514.csv
    |           position_log_20251122_092939.csv
    |           position_log_20251122_235805.csv
    |           position_log_20251123_000340.csv
    |           position_log_20251123_001936.csv
    |           position_log_20251123_003028.csv
    |           position_log_20251123_003553.csv
    |           position_log_20251123_022708.csv
    |           position_log_20251123_023456.csv
    |           position_log_20251123_024800.csv
    |           position_log_20251123_025107.csv
    |           position_log_20251123_030322.csv
    |           position_log_20251123_032914.csv
    |           position_log_20251123_032956.csv
    |           position_log_20251123_033105.csv
    |           position_log_20251123_033157.csv
    |           position_log_20251123_033358.csv
    |           position_log_20251123_040001.csv
    |           position_log_20251123_041533.csv
    |           position_log_20251123_042555.csv
    |           position_log_20251123_042932.csv
    |           position_log_20251123_043550.csv
    |           position_log_20251123_045033.csv
    |           position_log_20251123_045232.csv
    |           position_log_20251123_052004.csv
    |           position_log_20251123_063250.csv
    |           position_log_20251123_064418.csv
    |           position_log_20251123_064643.csv
    |           position_log_20251123_065430.csv
    |           position_log_20251123_065504.csv
    |           position_log_20251123_065627.csv
    |           position_log_20251123_070523.csv
    |           position_log_20251123_070708.csv
    |           position_log_20251123_071400.csv
    |           position_log_20251123_071600.csv
    |           position_log_20251123_071745.csv
    |           position_log_20251123_073006.csv
    |           position_log_20251123_073449.csv
    |           position_log_20251123_133529.csv
    |           position_log_20251123_134043.csv
    |           position_log_20251123_134138.csv
    |           position_log_20251123_140117.csv
    |           position_log_20251123_141358.csv
    |           position_log_20251123_141639.csv
    |           position_log_20251123_181419.csv
    |           position_log_20251123_183233.csv
    |           position_log_20251123_195146.csv
    |           position_log_20251123_195531.csv
    |           position_log_20251123_201119.csv
    |           position_log_20251123_212322.csv
    |           position_log_20251123_220541.csv
    |           position_log_20251123_233307.csv
    |           position_log_20251124_005556.csv
    |           position_log_20251124_195449.csv
    |           position_log_20251124_222739.csv
    |           position_log_20251124_223902.csv
    |           position_log_20251125_002906.csv
    |           position_log_20251125_002944.csv
    |           position_log_20251125_003426.csv
    |           position_log_20251125_003617.csv
    |           position_log_20251125_012605.csv
    |           position_log_20251125_014454.csv
    |           position_log_20251125_014519.csv
    |           position_log_20251125_014551.csv
    |           position_log_20251125_014809.csv
    |
    +---planning
    |       DEVELOPMENT-PROTOCOLS.md
    |       roadmap.md
    |
    +---research
    |       ai-sdr-examples.md
    |       competitive-analysis.md
    |       gnu-radio-api.md
    |       hackrf-python-libraries.md
    |       portapack-serial-console.md
    |       windows-sdr-software.md
    |
    +---sdr-gateway
    |   |   =0.2.0
    |   |   ANTENNA-ADVISOR-API.md
    |   |   ANTENNA-ADVISOR-COMPLETE-SUMMARY.md
    |   |   ARCHITECTURE.md
    |   |   AUDIT-REPORT-2025-11-24.md
    |   |   CODE-ANALYSIS-PHASE5.1.md
    |   |   GATEWAY-CONFIG-INVENTORY.md
    |   |   GATEWAY-QUICK-REFERENCE.md
    |   |   MANUAL-TEST-CHECKLIST.md
    |   |   PHASE2-COMPLETION.md
    |   |   PHASE4-COMPLETION.md
    |   |   PHASE4-DESIGN.md
    |   |   PHASE5-COMPLETE.md
    |   |   PHASE5-DESIGN.md
    |   |   PHASE5.1-SESSION-PROMPT.md
    |   |   PHASE5.1-TASK2-SESSION-PROMPT.md
    |   |   PHASE5A-COMPLETION.md
    |   |   PHASE5B-COMPLETION.md
    |   |   PHASE5C-COMPLETION.md
    |   |   PHASE5D-COMPLETION.md
    |   |   QUICK-FIX-RESULTS.md
    |   |   README.md
    |   |   requirements.txt
    |   |   SESSION-PROMPT-AUDIT.md
    |   |   SESSION-PROMPT-DATABASE-MIGRATION.md
    |   |   SESSION-PROMPT-PHASE4.md
    |   |   SESSION-PROMPT-PHASE5.md
    |   |   SESSION-PROMPT-SPECTRUM-STREAMING.md
    |   |   SESSION-PROMPT-SPECTRUM-VISUALIZATION.md
    |   |   SESSION-PROMPT-STREAMING-REDESIGN.md
    |   |   SESSION-PROMPT-TASK2-COMPLETION.md
    |   |   SESSION-PROMPT.md
    |   |   SESSION-REPORT-ANTENNA-ADVISOR-2025-11-23.md
    |   |   SESSION-REPORT-GATEWAY-TANK-COMPLETE.md
    |   |   SESSION-STATUS-2025-11-23-PHASE5.1-TASKS2-5.md
    |   |   SESSION-STATUS-2025-11-23-PHASE5.1.md
    |   |   SESSION-STATUS-2025-11-23-UI-FIXES.md
    |   |   SESSION-STATUS-2025-11-23.md
    |   |   SPECTRUM-STREAMING-TODO.md
    |   |   SPECTRUM-VISUALIZATION-COMPLETE.md
    |   |   STREAMING-MODE-SUCCESS.md
    |   |   STREAMING-V2-PLAN.md
    |   |   TEST-REPORT.md
    |   |   test_client_logging.py
    |   |   test_database_logger.py
    |   |   test_frequency_grouping.py
    |   |   test_live.py
    |   |   test_multi_client.py
    |   |   test_spectrum.py
    |   |   test_stability.py
    |   |   test_wideband.py
    |   |   test_wideband_logging.py
    |   |   TODO.md
    |   |
    |   +---docs
    |   |       API_REFERENCE.md
    |   |
    |   +---examples
    |   |       simple_client.py
    |   |
    |   +---src
    |   |   |   antenna_advisor.py
    |   |   |   client_manager.py
    |   |   |   conflict_detector.py
    |   |   |   database_logger.py
    |   |   |   frequency_scheduler.py
    |   |   |   gateway_service.py
    |   |   |   hackrf_backend.py
    |   |   |   libhackrf.so.0
    |   |   |   spectrum_analyzer.py
    |   |   |   tx_safety_manager.py
    |   |   |   wideband_capture.py
    |   |   |
    |   |   \---__pycache__
    |   |           antenna_advisor.cpython-312.pyc
    |   |           client_manager.cpython-312.pyc
    |   |           conflict_detector.cpython-312.pyc
    |   |           database_logger.cpython-312.pyc
    |   |           frequency_scheduler.cpython-312.pyc
    |   |           gateway_service.cpython-312.pyc
    |   |           hackrf_backend.cpython-312.pyc
    |   |           spectrum_analyzer.cpython-312.pyc
    |   |           tx_safety_manager.cpython-312.pyc
    |   |           wideband_capture.cpython-312.pyc
    |   |
    |   \---temp log
    |           log-sessie.md
    |           SESSION-JOURNEY-COMPLETE-2025-11-23.md
    |           SESSION-REPORT-TECHNICAL-OVERVIEW-2025-11-23.md
    |
    +---specs
    |       python-api-design.md
    |
    +---src
    |   \---claude_sdr
    |       |   types.py
    |       |   __init__.py
    |       |
    |       +---controllers
    |       |   |   portapack.py
    |       |   |   unified.py
    |       |   |   __init__.py
    |       |   |
    |       |   \---__pycache__
    |       |           portapack.cpython-312.pyc
    |       |           unified.cpython-312.pyc
    |       |           __init__.cpython-312.pyc
    |       |
    |       +---database
    |       |   |   app_models.py
    |       |   |   backup.py
    |       |   |   connection.py
    |       |   |   init_db.py
    |       |   |   migrate_adsb.py
    |       |   |   models.py
    |       |   |   __init__.py
    |       |   |
    |       |   \---__pycache__
    |       |           app_models.cpython-312.pyc
    |       |           backup.cpython-312.pyc
    |       |           connection.cpython-312.pyc
    |       |           init_db.cpython-312.pyc
    |       |           migrate_adsb.cpython-312.pyc
    |       |           models.cpython-312.pyc
    |       |           __init__.cpython-312.pyc
    |       |
    |       +---parsers
    |       |   |   adsb.py
    |       |   |   aprs.py
    |       |   |   __init__.py
    |       |   |
    |       |   \---__pycache__
    |       |           adsb.cpython-312.pyc
    |       |           aprs.cpython-312.pyc
    |       |           __init__.cpython-312.pyc
    |       |
    |       \---__pycache__
    |               types.cpython-312.pyc
    |               __init__.cpython-312.pyc
    |
    +---static
    |       adsb-dashboard.html
    |       app-registry.json
    |       aprs-rx-dashboard.html
    |       ar-view.html
    |       dashboard.html
    |       unified-dashboard.html
    |       unified-dashboard.js
    |       unified-styles.css
    |
    +---TANK-RECOVERY-2025-11-23
    |   |   extract_all_gateway_reads.py
    |   |   extract_from_jsonl.py
    |   |   FINAL-STATUS.md
    |   |   find_gateway_base.py
    |   |   gateway_service.py.RECOVERED
    |   |   gateway_service_BASE_FROM_JSONL.py
    |   |   gateway_service_FINAL_TANK.py
    |   |   gateway_service_TANK_EDITION.py
    |   |   operations_log.json
    |   |   reconstruct_all_files.py
    |   |   reconstruct_gateway_from_base.py
    |   |   reconstruct_gateway_service.py
    |   |   RECOVERY-REPORT.md
    |   |   TANK-INTEGRATION-COMPLETE.md
    |   |
    |   +---gateway_reads
    |   |       read_01_line_00018.py
    |   |       read_02_line_00152.py
    |   |       read_03_line_00160.py
    |   |       read_04_line_00262.py
    |   |       read_06_line_00401.py
    |   |       read_07_line_00408.py
    |   |       read_08_line_00411.py
    |   |       read_09_line_00512.py
    |   |       read_10_line_00515.py
    |   |       read_11_line_00521.py
    |   |       read_12_line_00537.py
    |   |       read_13_line_00593.py
    |   |       read_14_line_00600.py
    |   |       read_15_line_00648.py
    |   |       read_16_line_00727.py
    |   |       read_17_line_00840.py
    |   |
    |   \---recovered-files
    |           ANTENNA-ADVISOR-API.md
    |           ANTENNA-ADVISOR-COMPLETE-SUMMARY.md
    |           antenna_advisor.py
    |           conflict_detector.py
    |           GATEWAY-QUICK-REFERENCE.md
    |           QUICK-FIX-RESULTS.md
    |           SESSION-REPORT-ANTENNA-ADVISOR-2025-11-23.md
    |           STREAMING-MODE-SUCCESS.md
    |           STREAMING-V2-PLAN.md
    |           test_antenna_advisor.py
    |           test_antenna_caching.py
    |           test_caching_simple.py
    |           test_conflict_detection.py
    |           test_freeze_reproduction.py
    |           test_multi_app_compromise.py
    |           test_streaming_mode.py
    |           test_telescopic_length.py
    |           test_tune_500mhz.py
    |           test_tx_safety.py
    |           tx_safety_manager.py
    |
    +---tests
    |       test_portapack.py
    |
    \---__pycache__
            sdr_web_server.cpython-312.pyc
```
