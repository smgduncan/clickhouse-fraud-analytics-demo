# Recording the demonstration

The live walkthrough is designed for three to four minutes. Use the [runbook](DEMO_RUNBOOK.md) to check container health, seed state, and the generator before recording. Make a baseline snapshot if you want to repeat the same starting state.

1. Record the local dashboard at `http://127.0.0.1:18501` in a browser window large enough to show the metrics and investigation. Keep `.env`, terminal history, and other desktop windows out of the capture.
2. Introduce AFG as a fictional bank. Show the historical count and the measured live acknowledged rate. Explain that the rate is observed during this run, while the generator target is a setting.
3. Investigate `AFG-DEMO-001`, then inject one synthetic AUD 9,500 payment. Show its unique ID, measured visibility time, recent account history, and live feed.
4. Show the shared-device lead and expand the SQL and execution statistics. Explain that a shared device is a lead, not a fraud verdict.
5. Finish with the measured outcome and its limits. The single-event visibility time is not a percentile; the [benchmark report](BENCHMARKS.md) provides the separate 30-second trials and methodology.

For a short GIF, capture just the dashboard from the live-rate display through injection and the updated account results. Keep the full narration and methodological context in a video or accompanying text. Do not add a synthetic speed overlay or substitute benchmark numbers for the values shown in the recording.

The existing [static screenshot](../assets/dashboard.png) and [fallback notes](../assets/DEMO_FALLBACK.md) are available if a live recording fails. No video or GIF is bundled with the repository yet.
