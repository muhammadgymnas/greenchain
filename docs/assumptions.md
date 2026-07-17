# Assumptions Register — GreenChain

Setiap angka di pipeline berasal dari sini atau dari data seed. Data simulasi, tetapi
setiap asumsi punya sumber atau justifikasi. Presisi per-parameter tertutup oleh analisis
sensitivitas (lihat `outputs/sensitivity.csv`).

## Register asumsi (A1–A18)

| # | Parameter | Nilai | Tipe | Sumber / justifikasi |
|---|---|---|---|---|
| A1 | Populasi 27 kab/kota | tabel `data/raw/demand_nodes.csv`, total 50,05 jt | Data-kompilasi | Proyeksi BPS / Jabar Dalam Angka 2025 (dibulatkan ribuan; verifikasi opsional) |
| A2 | Konsumsi per kapita kategori | 1,2 kg/kapita/th | Asumsi | Kategori home-care liquid agregat; diuji sensitivitas ±20% |
| A3 | Horizon & sifat model | 1 tahun, deterministik, single-period | Desain | Scope v1 |
| A4 | Lokasi & kapasitas plant | `data/raw/plants.csv` (75.000 t = 125% demand) | Asumsi | Koridor industri Cikarang & Rancaekek, plausible FMCG |
| A5 | 12 kandidat DC & tier | `data/raw/candidate_dcs.csv` | Asumsi | Kawasan industri/logistik riil Jabar (Colliers: koridor timur = 72,8% stok gudang Greater Jakarta) |
| A6 | Faktor sirkuit jarak | 1,35 × haversine | Asumsi | Praktik umum estimasi jarak jalan; upgrade OSRM = ekstensi |
| A7 | Tarif primary (trailer) | Rp650/ton-km | Benchmark | Kisaran tarif pasar FTL antar-kota (mis. tronton/trailer Jawa ±Rp500–650/ton-km); cross-check build-up bahan bakar di bawah tabel |
| A8 | Tarif secondary (CDD) | Rp2.200/ton-km | Benchmark | Kisaran tarif pasar CDD payload ±4 t; cross-check build-up |
| A9 | Sewa gudang | Rp65rb (koridor timur) / Rp45rb (sekunder) per m²/bln | Benchmark | Prime dry warehouse Greater Jakarta > Rp100rb/m²/bln (JLL 2025, proyek Genesis); model memakai fasilitas non-prime |
| A10 | Opex tetap gudang | 60% dari sewa | Asumsi | Staf, utilitas, keamanan |
| A11 | Handling | Rp50.000/ton | Asumsi | In+out 3PL, dibulatkan |
| A12 | Faktor emisi truk | 0,101 / 0,223 kg CO₂e/ton-km | Benchmark | GLEC Framework v3.2 (WTW, AR6): artic 34–40t laden; rigid 7,5–12t |
| A13 | Energi variabel gudang | 8 kWh/ton throughput | Asumsi | Gudang ambient (forklift, konveyor, penerangan) |
| A14 | Faktor emisi listrik | 0,85 kg CO₂/kWh | Benchmark | Rata-rata sistem nasional yang umum dikutip; angka resmi tahunan: Ditjen Gatrik ESDM |
| A15 | Energi dasar per DC buka | S 20 / M 35 / L 60 MWh/th | Asumsi | Beban dasar gedung (AC kantor, penerangan area, keamanan) |
| A16 | Skenario pajak karbon | 0–1,5 jt Rp/ton | Kebijakan | Dasar Rp30rb/ton = tarif minimum UU HPP No. 7/2021 (floating, mengikuti harga bursa karbon; implementasi bertahap & sempat ditunda); skenario atas ≈ level harga karbon internasional |
| A17 | Solar (bahan bakar) | Biosolar subsidi Rp6.800/L; solar industri B40 Jawa ±Rp25.850/L (Jun 2026, sempat Rp30.550 Apr 2026) | Data | Pertamina/ANTARA & data penyalur; volatilitas & eksposur subsidi = alasan sensitivitas tarif ±30% |
| A18 | Seed & reproducibility | 42 | Desain | Semua run deterministik |

## Cross-check build-up tarif angkut

| Komponen | Primary (trailer, 24 t, ±3 km/L) | Secondary (CDD, 4 t, ±6 km/L) |
|---|---|---|
| BBM per ton-km @Biosolar Rp6.800/L | ±Rp94 | ±Rp283 |
| × faktor biaya total/BBM (±2,5: sopir, ban, perawatan, depresiasi, margin) | ±Rp236 | ±Rp708 |
| × faktor muatan balik kosong (±1,35) | ±Rp319 | ±Rp956 |
| Benchmark pasar (dipakai model) | **Rp650** | **Rp2.200** |
| Catatan | Selisih build-up vs pasar = tol, perizinan, asuransi, utilisasi < 100%, & porsi armada memakai solar non-subsidi (±Rp25.850/L) | idem |

## Data dictionary

| File | Kolom | Satuan | Sumber |
|---|---|---|---|
| `data/raw/demand_nodes.csv` | node_id, name, type, population_thousand, lat, lon | -, -, -, ribu jiwa, °, ° | A1 |
| `data/raw/plants.csv` | plant_id, name, lat, lon, capacity_ton_yr | -, -, °, °, ton/th | A4 |
| `data/raw/candidate_dcs.csv` | dc_id, name, lat, lon, tier, capacity_ton_yr, area_m2, rent_idr_m2_month, fixed_cost_idr_yr, handling_idr_ton | -, -, °, °, -, ton/th, m², Rp/m²/bln, Rp/th, Rp/ton | A5, A9–A11 |
| `data/processed/demand.csv` | node_id, demand_ton | -, ton/th | A1×A2 |
| `data/processed/dist_plant_dc.csv` | matriks jarak plant×DC | km | A6 |
| `data/processed/dist_dc_node.csv` | matriks jarak DC×node | km | A6 |

## Derivasi kunci
- **Demand:** `demand_ton[k] = population_thousand × 1000 × 1,2 kg / 1000`. Total = 60.055,2 ton/th.
- **Fixed cost DC:** `area × rent × 12 × 1,6` (faktor 1,6 = opex tetap 60% dari sewa; A10).
- **Sizing area:** DOS 14 hari, densitas efektif 0,75 t/m², faktor ruang 1,6 → L=2.000 m², M=1.000 m², S=500 m².
- **Emisi gudang:** variabel `8 kWh/ton × 0,85 kg/kWh` + basis tetap `base_kwh(tier) × 0,85` per DC yang dibuka.
