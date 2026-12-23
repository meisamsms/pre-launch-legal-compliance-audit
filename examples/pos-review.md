# Fictional checkout · RC8.3

**NOT_READY** · Known blocker F-025 · Limited review

One offline order used 2,500 cash and 5,000 by card. The earlier sandbox captured the card component twice after reconnection. A code change and successful unit checks exist on RC8.3. Finance approved the edit. A checkout replay and independent review remain outstanding.

The payments lead should rerun the split payment, reconnect twice and reconcile one 5,000 card capture, one 2,500 cash tender, a 7,500 receipt and zero outstanding balance. Preserve the original observation. Add current RETEST and independent REVIEW records only after the tests actually pass.

The audit also lacks confirmed markets, legal research and complete workflow coverage. Those gaps remain even after the POS defect closes. The decision applies only to this synthetic example.

[Machine-readable input](pos.json)
