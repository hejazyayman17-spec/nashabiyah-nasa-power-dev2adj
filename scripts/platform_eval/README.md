# Platform evaluation (run from the repository root, platform repo checked out beside it)
- band.js — does the platform's daily ET0 error band cover the real error? (6 stations with full station ET0; as-is and with the own cell removed)
- loso.js — leave-one-station-out test of the default wind factors (ordinary / exposed)
- om.js   — Open-Meteo recent analysis and 1/3/5/7-day forecasts vs stations, beside NASA raw and NASA corrected
  usage: node scripts/platform_eval/om.js ../syria-irrigation-platform/tools/om_eval/out/om.json
Results: results/platform_eval/*.json (2026-11-04)
