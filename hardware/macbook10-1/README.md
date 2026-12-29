# Hardware Profile: MacBook10,1 (2017 12-inch MacBook, Core i7-7Y75)

Optional hardware-specific optimizations verified on `MacBook10,1`:

1. **`macbook-power-tune`** -> `/usr/local/bin/macbook-power-tune`
   - Locks `cpuidle=menu`, `EPP=96`, `hwp_dynamic_boost=1`, `RAPL PL1=7.5W / PL2=10.5W` (verified with thin thermal pad mod; use `6.5W` without thermal pad), `TCC Offset=15 (85°C)`, `Intel HD 615 gt_min_freq=600 MHz`, and prevents Apple S3X NVMe (`106b:2003`) from entering `D3cold` on suspend.
2. **`99-apple-nvme-no-d3cold.rules`** -> `/etc/udev/rules.d/99-apple-nvme-no-d3cold.rules`
   - Prevents lid-close suspend/resume hangs caused by Apple S3X NVMe dropping off the PCIe bus in `D3cold`.
