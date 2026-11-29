# Data summary

Generated 2026-11-26 07:55 IST from `data_raw`; fire product VIIRS_NOAA20. Season = 15 Sep-30 Nov (77 days).

## Processing counts
- A0 detections downloaded (whole box): 199383
- A1 after removing duplicates: 199383
- fire_last_date: {2022: '2022-12-01', 2023: '2023-12-01', 2024: '2024-12-01', 2025: '2025-12-01', 2026: '2026-11-25'}
- A3 after dropping low-confidence / non-vegetation: 186137
- A3b inside 15 Sep-30 Nov: 186046
- A4 static cells removed (cell-seasons): 17
- A4 static detections removed: 352
- A5 study region (India) detections: 113597
- A5 Pakistan Punjab detections: 56631
- A5 other detections (context only): 15466
- A6 detections without wind (weight unknown, counted as 0): 1932
- D0 station-days downloaded: 14107
- D1 reference-monitor station-days: 12108
- D2 after coverage/range checks: 10653
- D3 network sites per city: {'Delhi': 39, 'Ghaziabad': 5, 'Other NCR': 13}
- D4 gap-fill factor (primary / network) and days filled in season: {2022: (0.796, 0), 2023: (None, 0), 2024: (None, 0), 2025: (0.933, 10), 2026: (1.115, 22)}

## Per season
| Season | Fire days | India fires | India FRP (GW·day) | share heading to Delhi | Pakistan Punjab fires | Pakistan FRP (GW·day) | share heading to Delhi | PM2.5 days (primary) | mean PM2.5 | worst day | Delhi network days | wind days |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2022 | 77 | 53,227 | 352.2 | 50% | 10,487 | 55.9 | 37% | 73 | 111 | 379 (2022-11-03) | 31 | 77 |
| 2023 | 77 | 36,022 | 230.3 | 70% | 9,897 | 49.9 | 48% | 77 | 137 | 358 (2023-11-04) | 0 | 77 |
| 2024 | 77 | 12,470 | 64.1 | 45% | 12,630 | 64.8 | 33% | 77 | 137 | 665 (2024-11-18) | 0 | 77 |
| 2025 | 77 | 5,702 | 27.5 | 70% | 11,982 | 58.8 | 40% | 77 | 126 | 326 (2025-11-12) | 75 | 77 |
| 2026 | 71 | 6,104 | 31.3 | 59% | 11,475 | 58.6 | 39% | 70 | 116 | 318 (2026-11-08) | 63 | 66 |

## Primary PM2.5 series (US Embassy, measured days only) vs Delhi network mean
| Season | days | r | primary / network mean |
|---|---|---|---|
| 2022 | 31 | 0.960 | 0.80 |
| 2023 | 0 | - | - |
| 2024 | 0 | - | - |
| 2025 | 70 | 0.986 | 0.94 |
| 2026 | 41 | 0.977 | 1.12 |

## Lagged correlation, all seasons pooled, target: log(PM2.5 / usual level), i.e. detrended
Pearson r on log(1 + fire series) on day t vs the target on day t + lag [naive 95% CI] (n).

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | +0.20 [+0.10,+0.29] (374) | +0.16 [+0.06,+0.26] (373) | +0.05 [-0.05,+0.15] (372) | -0.03 [-0.13,+0.07] (371) | -0.09 [-0.19,+0.01] (370) | -0.09 [-0.19,+0.01] (369) |
| India total FRP | +0.20 [+0.10,+0.30] (374) | +0.16 [+0.06,+0.26] (373) | +0.05 [-0.05,+0.15] (372) | -0.03 [-0.13,+0.07] (371) | -0.08 [-0.18,+0.02] (370) | -0.08 [-0.18,+0.02] (369) |
| India FRP x wind (10 m) | +0.26 [+0.16,+0.35] (374) | +0.29 [+0.20,+0.38] (373) | +0.15 [+0.05,+0.25] (372) | +0.04 [-0.06,+0.14] (371) | -0.05 [-0.15,+0.05] (370) | -0.06 [-0.17,+0.04] (369) |
| India FRP x wind (100 m) | +0.27 [+0.18,+0.36] (374) | +0.30 [+0.21,+0.39] (373) | +0.16 [+0.06,+0.26] (372) | +0.05 [-0.06,+0.15] (371) | -0.04 [-0.14,+0.06] (370) | -0.06 [-0.16,+0.04] (369) |
| Pakistan Punjab FRP x wind | +0.18 [+0.08,+0.28] (374) | +0.20 [+0.10,+0.29] (373) | +0.08 [-0.02,+0.18] (372) | +0.02 [-0.09,+0.12] (371) | -0.05 [-0.15,+0.05] (370) | -0.01 [-0.11,+0.09] (369) |
| India + Pakistan FRP x wind | +0.25 [+0.15,+0.34] (374) | +0.27 [+0.17,+0.36] (373) | +0.14 [+0.04,+0.24] (372) | +0.04 [-0.07,+0.14] (371) | -0.05 [-0.15,+0.05] (370) | -0.05 [-0.15,+0.05] (369) |
| India + Pakistan fire count | +0.19 [+0.09,+0.28] (374) | +0.15 [+0.05,+0.25] (373) | +0.04 [-0.06,+0.14] (372) | -0.02 [-0.12,+0.08] (371) | -0.07 [-0.17,+0.03] (370) | -0.06 [-0.16,+0.04] (369) |

Spearman rank correlation for the same pairs (robustness check):

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | +0.14 | +0.08 | +0.01 | -0.03 | -0.07 | -0.08 |
| India total FRP | +0.14 | +0.09 | +0.01 | -0.03 | -0.06 | -0.07 |
| India FRP x wind (10 m) | +0.19 | +0.22 | +0.11 | +0.03 | -0.05 | -0.08 |
| India FRP x wind (100 m) | +0.20 | +0.23 | +0.11 | +0.03 | -0.05 | -0.08 |
| Pakistan Punjab FRP x wind | +0.13 | +0.19 | +0.08 | -0.01 | -0.08 | -0.07 |
| India + Pakistan FRP x wind | +0.16 | +0.21 | +0.10 | +0.02 | -0.07 | -0.08 |
| India + Pakistan fire count | +0.14 | +0.09 | +0.01 | -0.03 | -0.05 | -0.04 |

Autocorrelation-adjusted 95% CI (effective n) for the Pearson table:

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | [+0.03,+0.36] (n_eff 129) | [-0.01,+0.32] (n_eff 128) | [-0.12,+0.22] (n_eff 128) | [-0.20,+0.15] (n_eff 128) | [-0.26,+0.08] (n_eff 127) | [-0.26,+0.08] (n_eff 127) |
| India total FRP | [+0.03,+0.36] (n_eff 132) | [-0.01,+0.33] (n_eff 132) | [-0.12,+0.22] (n_eff 132) | [-0.20,+0.14] (n_eff 131) | [-0.25,+0.09] (n_eff 131) | [-0.25,+0.09] (n_eff 131) |
| India FRP x wind (10 m) | [+0.11,+0.40] (n_eff 158) | [+0.14,+0.43] (n_eff 158) | [-0.01,+0.30] (n_eff 157) | [-0.12,+0.20] (n_eff 157) | [-0.20,+0.11] (n_eff 156) | [-0.22,+0.09] (n_eff 156) |
| India FRP x wind (100 m) | [+0.12,+0.41] (n_eff 155) | [+0.15,+0.44] (n_eff 154) | [+0.00,+0.31] (n_eff 154) | [-0.11,+0.20] (n_eff 154) | [-0.20,+0.12] (n_eff 153) | [-0.22,+0.10] (n_eff 153) |
| Pakistan Punjab FRP x wind | [+0.04,+0.32] (n_eff 176) | [+0.05,+0.33] (n_eff 176) | [-0.07,+0.23] (n_eff 175) | [-0.13,+0.17] (n_eff 175) | [-0.20,+0.10] (n_eff 174) | [-0.16,+0.14] (n_eff 174) |
| India + Pakistan FRP x wind | [+0.09,+0.39] (n_eff 155) | [+0.12,+0.41] (n_eff 155) | [-0.02,+0.29] (n_eff 154) | [-0.12,+0.19] (n_eff 154) | [-0.21,+0.10] (n_eff 154) | [-0.21,+0.11] (n_eff 153) |
| India + Pakistan fire count | [+0.01,+0.35] (n_eff 127) | [-0.02,+0.32] (n_eff 126) | [-0.13,+0.22] (n_eff 126) | [-0.19,+0.16] (n_eff 126) | [-0.24,+0.11] (n_eff 125) | [-0.23,+0.12] (n_eff 125) |

## Lagged correlation, all seasons pooled, target: log PM2.5 level
Pearson r on log(1 + fire series) on day t vs the target on day t + lag [naive 95% CI] (n).

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | +0.69 [+0.63,+0.74] (374) | +0.67 [+0.61,+0.72] (373) | +0.64 [+0.57,+0.69] (372) | +0.60 [+0.53,+0.66] (371) | +0.57 [+0.50,+0.64] (370) | +0.56 [+0.49,+0.63] (369) |
| India total FRP | +0.67 [+0.61,+0.72] (374) | +0.65 [+0.59,+0.71] (373) | +0.61 [+0.55,+0.67] (372) | +0.58 [+0.51,+0.64] (371) | +0.56 [+0.48,+0.62] (370) | +0.55 [+0.47,+0.62] (369) |
| India FRP x wind (10 m) | +0.62 [+0.55,+0.68] (374) | +0.64 [+0.58,+0.70] (373) | +0.59 [+0.52,+0.65] (372) | +0.54 [+0.46,+0.61] (371) | +0.50 [+0.42,+0.57] (370) | +0.49 [+0.41,+0.57] (369) |
| India FRP x wind (100 m) | +0.62 [+0.56,+0.68] (374) | +0.64 [+0.58,+0.70] (373) | +0.59 [+0.52,+0.65] (372) | +0.54 [+0.46,+0.61] (371) | +0.50 [+0.42,+0.57] (370) | +0.49 [+0.41,+0.57] (369) |
| Pakistan Punjab FRP x wind | +0.53 [+0.45,+0.60] (374) | +0.54 [+0.46,+0.61] (373) | +0.49 [+0.41,+0.56] (372) | +0.46 [+0.37,+0.53] (371) | +0.43 [+0.34,+0.51] (370) | +0.45 [+0.36,+0.53] (369) |
| India + Pakistan FRP x wind | +0.61 [+0.55,+0.67] (374) | +0.63 [+0.57,+0.69] (373) | +0.58 [+0.51,+0.65] (372) | +0.54 [+0.46,+0.61] (371) | +0.51 [+0.42,+0.58] (370) | +0.51 [+0.43,+0.58] (369) |
| India + Pakistan fire count | +0.65 [+0.58,+0.70] (374) | +0.64 [+0.57,+0.69] (373) | +0.60 [+0.53,+0.66] (372) | +0.57 [+0.50,+0.64] (371) | +0.56 [+0.48,+0.62] (370) | +0.56 [+0.48,+0.62] (369) |

Spearman rank correlation for the same pairs (robustness check):

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | +0.70 | +0.69 | +0.67 | +0.66 | +0.64 | +0.65 |
| India total FRP | +0.69 | +0.69 | +0.67 | +0.65 | +0.64 | +0.65 |
| India FRP x wind (10 m) | +0.60 | +0.63 | +0.59 | +0.56 | +0.55 | +0.55 |
| India FRP x wind (100 m) | +0.60 | +0.64 | +0.59 | +0.56 | +0.55 | +0.54 |
| Pakistan Punjab FRP x wind | +0.53 | +0.55 | +0.51 | +0.49 | +0.48 | +0.49 |
| India + Pakistan FRP x wind | +0.60 | +0.63 | +0.59 | +0.57 | +0.55 | +0.56 |
| India + Pakistan fire count | +0.66 | +0.66 | +0.64 | +0.63 | +0.63 | +0.64 |

Autocorrelation-adjusted 95% CI (effective n) for the Pearson table:

| Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|
| India fire count | [+0.51,+0.81] (n_eff 51) | [+0.49,+0.80] (n_eff 51) | [+0.44,+0.78] (n_eff 51) | [+0.39,+0.75] (n_eff 51) | [+0.35,+0.73] (n_eff 51) | [+0.34,+0.73] (n_eff 51) |
| India total FRP | [+0.49,+0.79] (n_eff 56) | [+0.47,+0.78] (n_eff 56) | [+0.42,+0.76] (n_eff 56) | [+0.37,+0.73] (n_eff 55) | [+0.34,+0.72] (n_eff 55) | [+0.33,+0.71] (n_eff 55) |
| India FRP x wind (10 m) | [+0.47,+0.73] (n_eff 85) | [+0.50,+0.75] (n_eff 84) | [+0.43,+0.71] (n_eff 84) | [+0.37,+0.68] (n_eff 84) | [+0.32,+0.65] (n_eff 84) | [+0.31,+0.64] (n_eff 84) |
| India FRP x wind (100 m) | [+0.47,+0.74] (n_eff 81) | [+0.49,+0.76] (n_eff 81) | [+0.42,+0.71] (n_eff 81) | [+0.36,+0.68] (n_eff 80) | [+0.32,+0.65] (n_eff 80) | [+0.31,+0.64] (n_eff 80) |
| Pakistan Punjab FRP x wind | [+0.38,+0.65] (n_eff 106) | [+0.39,+0.66] (n_eff 106) | [+0.33,+0.62] (n_eff 106) | [+0.29,+0.60] (n_eff 105) | [+0.26,+0.57] (n_eff 105) | [+0.28,+0.59] (n_eff 105) |
| India + Pakistan FRP x wind | [+0.46,+0.73] (n_eff 82) | [+0.48,+0.75] (n_eff 81) | [+0.41,+0.71] (n_eff 81) | [+0.36,+0.68] (n_eff 81) | [+0.32,+0.65] (n_eff 81) | [+0.32,+0.65] (n_eff 80) |
| India + Pakistan fire count | [+0.45,+0.79] (n_eff 49) | [+0.44,+0.78] (n_eff 49) | [+0.38,+0.75] (n_eff 49) | [+0.35,+0.74] (n_eff 49) | [+0.32,+0.72] (n_eff 49) | [+0.33,+0.73] (n_eff 49) |

## By season, target PM2.5 anomaly (log ratio): r at each lag
| Season | Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|---|
| 2022 | India count | +0.27 | +0.18 | +0.05 | -0.08 | -0.15 | -0.10 |
| 2022 | India x wind | +0.41 | +0.37 | +0.20 | +0.06 | -0.02 | +0.01 |
| 2022 | India+Pak x wind | +0.42 | +0.33 | +0.14 | +0.02 | -0.05 | -0.02 |
| 2023 | India count | +0.27 | +0.30 | +0.16 | -0.02 | -0.18 | -0.21 |
| 2023 | India x wind | +0.28 | +0.35 | +0.21 | +0.00 | -0.17 | -0.20 |
| 2023 | India+Pak x wind | +0.23 | +0.30 | +0.21 | +0.05 | -0.15 | -0.20 |
| 2024 | India count | +0.24 | +0.15 | +0.04 | +0.02 | -0.07 | -0.06 |
| 2024 | India x wind | +0.24 | +0.33 | +0.23 | +0.12 | -0.07 | -0.14 |
| 2024 | India+Pak x wind | +0.26 | +0.37 | +0.28 | +0.14 | -0.04 | -0.08 |
| 2025 | India count | +0.20 | +0.11 | +0.00 | -0.04 | +0.01 | +0.01 |
| 2025 | India x wind | +0.30 | +0.19 | -0.05 | +0.00 | -0.03 | +0.04 |
| 2025 | India+Pak x wind | +0.23 | +0.17 | -0.06 | -0.03 | -0.04 | +0.07 |
| 2026 | India count | +0.14 | +0.14 | +0.06 | +0.10 | +0.09 | +0.02 |
| 2026 | India x wind | +0.12 | +0.26 | +0.14 | +0.08 | +0.09 | +0.02 |
| 2026 | India+Pak x wind | +0.09 | +0.20 | +0.10 | +0.04 | +0.05 | +0.04 |

## By season, target PM2.5 level (log): r at each lag
| Season | Series | lag 0 | lag 1 | lag 2 | lag 3 | lag 4 | lag 5 |
|---|---|---|---|---|---|---|---|
| 2022 | India count | +0.73 | +0.69 | +0.63 | +0.56 | +0.50 | +0.51 |
| 2022 | India x wind | +0.76 | +0.75 | +0.68 | +0.59 | +0.54 | +0.54 |
| 2022 | India+Pak x wind | +0.76 | +0.72 | +0.64 | +0.57 | +0.53 | +0.52 |
| 2023 | India count | +0.72 | +0.73 | +0.69 | +0.64 | +0.60 | +0.60 |
| 2023 | India x wind | +0.67 | +0.70 | +0.66 | +0.59 | +0.55 | +0.55 |
| 2023 | India+Pak x wind | +0.70 | +0.72 | +0.70 | +0.65 | +0.60 | +0.59 |
| 2024 | India count | +0.80 | +0.77 | +0.72 | +0.71 | +0.68 | +0.69 |
| 2024 | India x wind | +0.50 | +0.53 | +0.48 | +0.41 | +0.33 | +0.29 |
| 2024 | India+Pak x wind | +0.43 | +0.47 | +0.42 | +0.34 | +0.26 | +0.24 |
| 2025 | India count | +0.82 | +0.78 | +0.75 | +0.73 | +0.74 | +0.74 |
| 2025 | India x wind | +0.76 | +0.73 | +0.63 | +0.65 | +0.63 | +0.65 |
| 2025 | India+Pak x wind | +0.74 | +0.72 | +0.64 | +0.65 | +0.64 | +0.67 |
| 2026 | India count | +0.75 | +0.76 | +0.71 | +0.74 | +0.74 | +0.68 |
| 2026 | India x wind | +0.48 | +0.60 | +0.56 | +0.54 | +0.56 | +0.55 |
| 2026 | India+Pak x wind | +0.47 | +0.57 | +0.54 | +0.53 | +0.57 | +0.61 |

## Same-day India fire count vs PM2.5 level, 15 Sep-23 Oct (the press window, plain Pearson on raw values like the press figures)
| Season | r | n |
|---|---|---|
| 2022 | +0.77 | 38 |
| 2023 | +0.70 | 39 |
| 2024 | +0.57 | 39 |
| 2025 | +0.90 | 39 |
| 2026 | +0.47 | 38 |

Lag-1 autocorrelations used for n_eff: {'n_fires_l': 0.831, 'frp_l': 0.811, 'upw_l': 0.691, 'upw100_l': 0.706, 'upw_pk_l': 0.612, 'upw_all_l': 0.704, 'n_all_l': 0.841, 'pm_log': 0.912, 'pm_anom': 0.588}

## PM2.5 stations used
- Delhi: Alipur, Delhi - DPCC (OpenAQ 6932, CPCB)
- Delhi: Anand Vihar, New Delhi - DPCC (OpenAQ 235, CPCB)
- Delhi: Ashok Vihar, Delhi - DPCC (OpenAQ 8917, CPCB)
- Delhi: Aya Nagar, New Delhi - IMD (OpenAQ 5570, CPCB)
- Delhi: Bawana, Delhi - DPCC (OpenAQ 8472, CPCB)
- Delhi: Burari Crossing, New Delhi - IMD (OpenAQ 5541, CPCB)
- Delhi: CRRI Mathura Road, New Delhi - IMD (OpenAQ 5627, CPCB)
- Delhi: Chandni Chowk, Delhi - IITM (OpenAQ 11603, CPCB)
- Delhi: DTU, New Delhi - CPCB (OpenAQ 5626, CPCB)
- Delhi: Dr. Karni Singh Shooting Range, Delhi - DPCC (OpenAQ 6934, CPCB)
- Delhi: Dwarka-Sector 8, Delhi - DPCC (OpenAQ 6931, CPCB)
- Delhi: IGI Airport (T3), Delhi - IMD (OpenAQ 5650, CPCB)
- Delhi: IHBAS, Dilshad Garden,New Delhi - CPCB (OpenAQ 6359, CPCB)
- Delhi: ITO, Delhi - CPCB (OpenAQ 10489, caaqm)
- Delhi: ITO, New Delhi - CPCB (OpenAQ 5613, CPCB)
- Delhi: Jahangirpuri, Delhi - DPCC (OpenAQ 8235, CPCB)
- Delhi: Jawaharlal Nehru Stadium, Delhi - DPCC (OpenAQ 6957, CPCB)
- Delhi: Lodhi Road, Delhi - IITM (OpenAQ 11607, CPCB)
- Delhi: Lodhi Road, New Delhi - IMD (OpenAQ 5634, CPCB)
- Delhi: Major Dhyan Chand National Stadium, Delhi - DPCC (OpenAQ 6929, CPCB)
- Delhi: Mandir Marg, New Delhi - DPCC (OpenAQ 6358, CPCB)
- Delhi: Mundka, Delhi - DPCC (OpenAQ 10486, CPCB)
- Delhi: NSIT Dwarka, Delhi - CPCB (OpenAQ 5622, CPCB)
- Delhi: Najafgarh, Delhi - DPCC (OpenAQ 10488, CPCB)
- Delhi: Narela, Delhi - DPCC (OpenAQ 10485, CPCB)
- Delhi: Nehru Nagar, Delhi - DPCC (OpenAQ 8365, CPCB)
- Delhi: New Delhi (OpenAQ 8118, AirNow) PRIMARY SERIES
- Delhi: North Campus, DU, Delhi - IMD (OpenAQ 5610, CPCB)
- Delhi: Okhla Phase-2, Delhi - DPCC (OpenAQ 8239, CPCB)
- Delhi: Patparganj, Delhi - DPCC (OpenAQ 6960, CPCB)
- Delhi: Punjabi Bagh, Delhi - DPCC (OpenAQ 50, CPCB)
- Delhi: Punjabi Bagh, Delhi - DPCC (OpenAQ 6357, caaqm)
- Delhi: Pusa, Delhi - DPCC (OpenAQ 6356, CPCB)
- Delhi: Pusa, Delhi - IMD (OpenAQ 5404, CPCB)
- Delhi: R K Puram, Delhi - DPCC (OpenAQ 17, CPCB)
- Delhi: R K Puram, Delhi - DPCC (OpenAQ 7044, caaqm)
- Delhi: Rohini, Delhi - DPCC (OpenAQ 10831, CPCB)
- Delhi: Shadipur, Delhi - CPCB (OpenAQ 5630, CPCB)
- Delhi: Sirifort, Delhi - CPCB (OpenAQ 5586, CPCB)
- Delhi: Sonia Vihar, Delhi - DPCC (OpenAQ 8475, CPCB)
- Delhi: Sri Aurobindo Marg, Delhi - DPCC (OpenAQ 10484, CPCB)
- Delhi: Vivek Vihar, Delhi - DPCC (OpenAQ 6938, CPCB)
- Delhi: Wazirpur, Delhi - DPCC (OpenAQ 8915, CPCB)
- Ghaziabad: Indirapuram, Ghaziabad - UPPCB (OpenAQ 6924, CPCB)
- Ghaziabad: Loni, Ghaziabad - UPPCB (OpenAQ 7005, CPCB)
- Ghaziabad: Sanjay Nagar, Ghaziabad - UPPCB (OpenAQ 10919, CPCB)
- Ghaziabad: Sector - 62, Noida, UP - IMD (OpenAQ 5616, CPCB)
- Ghaziabad: Vasundhara, Ghaziabad - UPPCB (OpenAQ 5665, CPCB)
- Other NCR: Arya Nagar, Bahadurgarh - HSPCB (OpenAQ 6936, CPCB)
- Other NCR: Knowledge Park - III, Greater Noida - UPPCB (OpenAQ 6978, CPCB)
- Other NCR: Knowledge Park - V, Greater Noida - UPPCB (OpenAQ 6986, CPCB)
- Other NCR: NISE Gwal Pahari, Gurugram - IMD (OpenAQ 10921, CPCB)
- Other NCR: New Industrial Town, Faridabad - HSPCB (OpenAQ 10920, CPCB)
- Other NCR: Sector - 125, Noida, UP - UPPCB (OpenAQ 5598, CPCB)
- Other NCR: Sector 30, Faridabad - HSPCB (OpenAQ 10820, CPCB)
- Other NCR: Sector- 16A, Faridabad - HSPCB (OpenAQ 5617, caaqm)
- Other NCR: Sector-1, Noida - UPPCB (OpenAQ 6980, CPCB)
- Other NCR: Sector-116, Noida - UPPCB (OpenAQ 6988, CPCB)
- Other NCR: Sector-51, Gurugram - HSPCB (OpenAQ 10825, CPCB)
- Other NCR: Teri Gram, Gurugram - HSPCB (OpenAQ 10900, CPCB)
- Other NCR: Vikas Sadan, Gurugram - HSPCB (OpenAQ 301, CPCB)