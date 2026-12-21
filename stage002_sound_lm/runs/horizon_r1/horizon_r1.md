## speech: 37 clips, 37 performers

### snr_db

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-1ms | -0.83 | -0.93 | -0.73 | -0.00 | 5.26 | 3.09 | nan | 2.77 | lpc | -5.26 dB (-7.33 to -3.40) | 37 | no |
| 1-10ms | -1.01 | -0.95 | -0.91 | -0.77 | 0.46 | 0.26 | nan | 2.99 | lpc | -1.23 dB (-2.54 to -0.15) | 37 | no |
| 10-50ms | -1.96 | -1.18 | -1.08 | -1.39 | -0.19 | -2.94 | nan | 2.45 | lpc | -1.20 dB (-2.47 to -0.16) | 37 | no |
| 50-100ms | -4.43 | -2.88 | -3.13 | -3.11 | -1.24 | -6.69 | nan | 1.42 | lpc | -1.87 dB (-3.58 to -0.52) | 37 | no |
| 100-250ms | -0.84 | -0.40 | -0.43 | -0.20 | -0.00 | -4.12 | nan | 3.48 | lpc | -0.20 dB (-0.48 to +0.02) | 37 | no |
| 250-500ms | -0.93 | -0.82 | -0.58 | -0.38 | -0.00 | -4.92 | nan | 3.30 | lpc | -0.38 dB (-0.82 to -0.07) | 37 | no |
| 500-1000ms | -0.64 | -0.31 | -0.32 | -0.20 | 0.00 | -5.47 | nan | 4.07 | lpc | -0.20 dB (-0.44 to -0.03) | 37 | no |
| 1000-2000ms | -0.01 | -0.01 | -0.01 | -0.00 | 0.00 | -2.43 | nan | 4.07 | lpc | -0.00 dB (-0.00 to +0.00) | 37 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on snr_db: none**

### mel

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 2.18 | 2.08 | 2.05 | 2.26 | 4.19 | 1.86 | 1.77 | 1.01 | hold | -0.48 (-0.71 to -0.24) | 37 | no |
| 50-100ms | 2.60 | 2.31 | 2.37 | 2.48 | 4.14 | 2.56 | 2.44 | 0.95 | hold | -0.04 (-0.45 to +0.35) | 37 | no |
| 100-250ms | 2.73 | 2.66 | 2.79 | 2.84 | 4.08 | 3.01 | 2.84 | 1.00 | hold | -0.00 (-0.43 to +0.47) | 37 | no |
| 250-500ms | 3.34 | 3.35 | 3.36 | 3.21 | 4.27 | 3.64 | 3.44 | 1.02 | hold | +0.23 (-0.24 to +0.74) | 37 | no |
| 500-1000ms | 3.48 | 3.51 | 3.41 | 3.27 | 4.08 | 3.89 | 3.68 | 1.00 | hold | +0.42 (-0.10 to +1.00) | 37 | no |
| 1000-2000ms | 3.93 | 3.92 | 3.89 | 3.84 | 4.54 | 3.46 | 3.26 | 1.03 | hold | -0.58 (-0.86 to -0.31) | 37 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on mel: none**

### cents

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 788.83 | 576.25 | 253.89 | 637.43 | 477.28 | 580.29 | 516.97 | 112.06 | hold | -53.50 (-134.41 to -2.62) | 7 | no |
| 50-100ms | 1007.59 | 938.65 | 371.48 | 831.50 | nan | 751.63 | 508.94 | 11.58 | hold | -249.34 (-1051.02 to +283.53) | 4 | no |
| 100-250ms | 1413.09 | 864.58 | 327.03 | 500.26 | 516.92 | 818.47 | 637.67 | 91.65 | hold | -290.41 (-959.56 to +118.98) | 5 | no |
| 250-500ms | 1482.09 | 1462.97 | 1231.94 | 910.38 | nan | 940.50 | 1073.80 | 41.85 | hold | -463.28 (-1150.52 to +223.95) | 4 | no |
| 500-1000ms | 1753.30 | 1905.66 | 1849.53 | 1524.80 | nan | 1025.68 | 1130.88 | 73.62 | period | -752.36 (-1647.42 to +297.16) | 5 | no |
| 1000-2000ms | 1438.79 | 1685.72 | 1901.78 | 1283.95 | nan | 819.94 | 915.05 | 68.12 | hold | -296.44 (-1385.33 to +1045.03) | 5 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on cents: none**

- Near-perfect (waveform SNR >= 20 dB) for lpc: never
- Near-perfect (waveform SNR >= 20 dB) for period: never
- Near-perfect (waveform SNR >= 20 dB) for model_L10: never
- Near-perfect (waveform SNR >= 20 dB) for codec_ceiling: never

### Lead-in sweep (MusicGen), log-mel error; gain of each step up, 95% CI

| horizon | 0.1 s | 1 s | 3 s | 10 s | 0.1->1 s | 1->3 s | 3->10 s | lead-in where more stops helping | ratio lead-in : horizon |
|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 2.180 | 2.084 | 2.052 | 2.259 | +0.096 (-0.116 to +0.306) | +0.032 (-0.082 to +0.156) | -0.207 (-0.320 to -0.099) | 0.1 s | 2.0 : 1 |
| 50-100ms | 2.603 | 2.306 | 2.365 | 2.480 | +0.298 (+0.082 to +0.513) | -0.060 (-0.185 to +0.059) | -0.114 (-0.285 to +0.041) | 1 s | 10.0 : 1 |
| 100-250ms | 2.729 | 2.658 | 2.792 | 2.837 | +0.071 (-0.142 to +0.280) | -0.134 (-0.252 to -0.029) | -0.045 (-0.178 to +0.099) | 0.1 s | 0.4 : 1 |
| 250-500ms | 3.341 | 3.347 | 3.355 | 3.215 | -0.006 (-0.183 to +0.191) | -0.008 (-0.115 to +0.103) | +0.141 (-0.016 to +0.312) | 0.1 s | 0.2 : 1 |
| 500-1000ms | 3.483 | 3.509 | 3.411 | 3.266 | -0.026 (-0.170 to +0.123) | +0.098 (+0.018 to +0.178) | +0.145 (+0.059 to +0.245) | 10 s | 10.0 : 1 |
| 1000-2000ms | 3.929 | 3.921 | 3.887 | 3.841 | +0.008 (-0.074 to +0.082) | +0.034 (-0.022 to +0.094) | +0.046 (-0.014 to +0.106) | 0.1 s | 0.1 : 1 |

## singing: 20 clips, 20 performers

### snr_db

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-1ms | -0.45 | -0.35 | 0.35 | -0.35 | 7.03 | 9.96 | nan | 2.61 | period | -10.31 dB (-14.01 to -6.44) | 20 | no |
| 1-10ms | -0.40 | -0.05 | -0.22 | -0.36 | 2.64 | 6.80 | nan | 2.77 | period | -7.17 dB (-10.53 to -3.99) | 20 | no |
| 10-50ms | -1.34 | -0.89 | -0.59 | -0.78 | -0.19 | 0.29 | nan | 3.01 | period | -1.07 dB (-3.41 to +0.92) | 20 | no |
| 50-100ms | -1.41 | -1.29 | -1.26 | -1.17 | -0.27 | -2.59 | nan | 3.08 | lpc | -0.90 dB (-2.37 to +0.32) | 20 | no |
| 100-250ms | -0.86 | -1.09 | -0.99 | -1.00 | -0.19 | -2.85 | nan | 3.13 | lpc | -0.81 dB (-2.16 to +0.04) | 20 | no |
| 250-500ms | -1.49 | -1.38 | -1.09 | -1.19 | -0.24 | -3.56 | nan | 3.36 | lpc | -0.96 dB (-2.72 to +0.01) | 20 | no |
| 500-1000ms | -0.08 | -0.12 | -0.23 | -0.19 | -0.05 | -2.51 | nan | 3.62 | lpc | -0.14 dB (-0.24 to -0.03) | 20 | no |
| 1000-2000ms | -0.11 | -0.27 | -0.29 | -0.18 | -0.00 | -2.21 | nan | 4.42 | lpc | -0.18 dB (-0.31 to -0.08) | 20 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on snr_db: none**

### mel

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 1.78 | 1.82 | 1.86 | 1.89 | 3.95 | 1.19 | 1.09 | 1.29 | hold | -0.79 (-1.07 to -0.53) | 20 | no |
| 50-100ms | 2.17 | 2.18 | 2.23 | 2.21 | 4.49 | 1.66 | 1.56 | 1.34 | hold | -0.65 (-1.00 to -0.29) | 20 | no |
| 100-250ms | 2.67 | 2.62 | 2.63 | 2.59 | 4.68 | 2.23 | 2.14 | 1.27 | hold | -0.45 (-0.96 to +0.03) | 20 | no |
| 250-500ms | 3.27 | 3.26 | 3.15 | 3.18 | 4.88 | 2.65 | 2.60 | 1.32 | hold | -0.58 (-1.17 to -0.03) | 20 | no |
| 500-1000ms | 3.47 | 3.35 | 3.17 | 3.16 | 4.94 | 2.87 | 2.74 | 1.40 | hold | -0.42 (-0.99 to +0.08) | 20 | no |
| 1000-2000ms | 3.49 | 3.35 | 3.20 | 3.13 | 4.77 | 3.04 | 2.93 | 1.36 | hold | -0.20 (-0.56 to +0.17) | 20 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on mel: none**

### cents

| horizon | model_L0.1 | model_L1 | model_L3 | model_L10 | lpc | period | hold | codec_ceiling | best baseline | model_L10 vs it (95% CI) | performers | clearly beats? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 205.61 | 185.14 | 21.29 | 182.08 | 875.65 | 34.14 | 33.20 | 14.63 | period | -165.06 (-490.80 to +6.18) | 10 | no |
| 50-100ms | 397.23 | 202.57 | 57.14 | 119.61 | 830.31 | 33.80 | 30.80 | 11.93 | hold | -91.12 (-285.94 to +17.12) | 7 | no |
| 100-250ms | 779.64 | 268.44 | 122.51 | 182.15 | 64.67 | 231.16 | 304.22 | 237.77 | period | -132.14 (-295.89 to -15.77) | 12 | no |
| 250-500ms | 1648.64 | 193.55 | 384.69 | 527.32 | 107.98 | 390.48 | 461.58 | 11.83 | lpc | -268.49 (-535.04 to -1.93) | 2 | no |
| 500-1000ms | 1335.55 | 760.61 | 936.53 | 951.49 | 321.65 | 396.30 | 463.95 | 90.72 | hold | -686.87 (-1058.43 to -259.22) | 16 | no |
| 1000-2000ms | 1295.67 | 1025.12 | 969.25 | 1084.13 | 38.56 | 560.97 | 627.50 | 67.90 | hold | -659.77 (-1042.57 to -223.21) | 15 | no |

**Longest horizon where MusicGen (10 s heard) clearly beats the best simple baseline on cents: none**

- Near-perfect (waveform SNR >= 20 dB) for lpc: never
- Near-perfect (waveform SNR >= 20 dB) for period: never
- Near-perfect (waveform SNR >= 20 dB) for model_L10: never
- Near-perfect (waveform SNR >= 20 dB) for codec_ceiling: never

### Lead-in sweep (MusicGen), log-mel error; gain of each step up, 95% CI

| horizon | 0.1 s | 1 s | 3 s | 10 s | 0.1->1 s | 1->3 s | 3->10 s | lead-in where more stops helping | ratio lead-in : horizon |
|---|---|---|---|---|---|---|---|---|---|
| 10-50ms | 1.783 | 1.824 | 1.856 | 1.887 | -0.040 (-0.135 to +0.058) | -0.033 (-0.154 to +0.104) | -0.031 (-0.097 to +0.032) | 0.1 s | 2.0 : 1 |
| 50-100ms | 2.168 | 2.179 | 2.226 | 2.210 | -0.011 (-0.207 to +0.199) | -0.047 (-0.169 to +0.077) | +0.016 (-0.130 to +0.148) | 0.1 s | 1.0 : 1 |
| 100-250ms | 2.675 | 2.625 | 2.630 | 2.592 | +0.050 (-0.155 to +0.238) | -0.005 (-0.158 to +0.145) | +0.038 (-0.115 to +0.195) | 0.1 s | 0.4 : 1 |
| 250-500ms | 3.270 | 3.264 | 3.147 | 3.176 | +0.006 (-0.235 to +0.217) | +0.117 (-0.014 to +0.246) | -0.029 (-0.187 to +0.145) | 0.1 s | 0.2 : 1 |
| 500-1000ms | 3.472 | 3.354 | 3.170 | 3.161 | +0.118 (-0.082 to +0.295) | +0.184 (+0.089 to +0.297) | +0.009 (-0.097 to +0.114) | 3 s | 3.0 : 1 |
| 1000-2000ms | 3.493 | 3.351 | 3.202 | 3.130 | +0.141 (+0.038 to +0.260) | +0.149 (+0.053 to +0.249) | +0.072 (+0.001 to +0.150) | 10 s | 5.0 : 1 |
