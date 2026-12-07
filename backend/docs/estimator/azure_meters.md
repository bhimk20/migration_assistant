# Azure Retail Prices API: meter reference (eastus)

Source: `https://prices.azure.com/api/retail/prices`, no auth, `api-version=2023-01-01-preview`, OData `$filter`. Filter values are case-sensitive. Responses are paged (`NextPageLink`, max 1000 items per page). Queried 2026-12-05 (environment date). All prices USD, list, `type` = `Consumption` unless stated. Prices are a snapshot; re-check before relying on them.

Items marked **[unconfirmed]** could not be verified against Microsoft docs or the pricing calculator in this run. Values are exactly as returned by the API.

## General gotchas

- **Rate limiting**: rapid sequential calls returned HTTP 429. Back off (5 to 10 s) and retry.
- **Case and spacing**: `skuName` is case-sensitive and spacing matters. App Service P1v3 is `skuName eq 'P1 v3'` (with a space). `skuName eq 'P1v3'` returns 0 items. P0v3 is `P0v3` (no space).
- **Linux vs Windows**: the Linux App Service plan has a `- Linux` suffix on `productName`. VM Windows images have a ` Windows` suffix on `productName`. Filter on `productName`, not only on `armSkuName`, or Windows and Spot rows leak in.
- **Spot / Low Priority** appear as separate `skuName` values (`Standard_D2s_v5 Spot`, `... Low Priority`) with the same `armSkuName`. Filter `skuName` exactly to exclude them.
- **DevTestConsumption** is a separate `type`. Filter `type eq 'Consumption'` for production pricing.
- **Reservation** rows: `retailPrice` and `unitPrice` are the **total term price** (1-year or 3-year), but `unitOfMeasure` says `1 Hour`. Monthly equivalent = `retailPrice / (12 × years)` for a 1-year term, or `/ (36)` for 3 years. Plan's assumption confirmed by values (e.g. D4s_v5 1-year 1038, 3-year 1993, vs PAYG 0.192/h × 8760 = 1682). Docs not checked.
- **Savings plan** data is in `savingsPlan[]` on the `Consumption` row (`term` = `1 Year` / `3 Years`, `unitPrice` and `retailPrice` = per-hour discounted price). Present on compute rows (VM, App Service, SQL, PostgreSQL, Cosmos, Functions: Flex Consumption and Premium rows). Not present on storage, Redis, Service Bus, Bandwidth, Front Door, Load Balancer, App Gateway rows. Functions Standard (consumption) rows have no savingsPlan.
- **tierMinimumUnits**: rows of the same meter with ascending `tierMinimumUnits` and decreasing `retailPrice`. Interpreted here as: usage above that many units is charged at that row's price, with the `0` row applying from the start. This interpretation is **inferred from the values** (free tiers at `0` with price `0.0`, decreasing prices), not from published docs. Confirm before billing-grade use.
- **Duplicate rows**: `SQL Database ... Compute Gen5` `2 vCore` returned two identical rows with the same `meterId`. Dedupe by `meterId` or pick the first.

---

## 1. Virtual Machines

Filter (Linux PAYG, verified: 1 row):
```
serviceName eq 'Virtual Machines' and armRegionName eq 'eastus' and armSkuName eq 'Standard_D4s_v5' and skuName eq 'Standard_D4s_v5' and productName eq 'Virtual Machines Dsv5 Series' and type eq 'Consumption'
```
Discovery filter (returns all variants, used for fixtures): `serviceName eq 'Virtual Machines' and armRegionName eq 'eastus' and armSkuName eq 'Standard_D4s_v5'`

- serviceName: `Virtual Machines`
- productName: Linux `Virtual Machines Dsv5 Series` (B-series: `Virtual Machines BS Series`); Windows adds ` Windows` suffix (`Virtual Machines Dsv5 Series Windows`, `Virtual Machines BS Series Windows`)
- skuName: `Standard_D2s_v5`, `Standard_D4s_v5`, `B2s` (B-series skuName is the short size name, not `Standard_B2s`); Spot `... Spot`; Low Priority `... Low Priority`
- meterName: `D2s v5`, `D4s v5`, `B2s` (Spot: `D2s v5 Spot`; Low Priority: `D2s v5 Low Priority`)
- unitOfMeasure: `1 Hour`
- tierMinimumUnits: `0` (no tiers)

eastus prices (per hour):

| Size | Variant | type | retailPrice |
|---|---|---|---|
| Standard_D2s_v5 | Linux PAYG | Consumption | 0.096 |
| Standard_D2s_v5 | Windows PAYG | Consumption | 0.188 |
| Standard_D2s_v5 | Windows | DevTestConsumption | 0.096 |
| Standard_D2s_v5 | Spot Linux | Consumption | 0.020266 |
| Standard_D2s_v5 | Spot Windows | Consumption | 0.039687 |
| Standard_D2s_v5 | Low Priority Linux | Consumption | 0.0192 |
| Standard_D2s_v5 | Low Priority Windows | Consumption | 0.0752 |
| Standard_D2s_v5 | 1-year reservation (total) | Reservation | 519 |
| Standard_D2s_v5 | 3-year reservation (total) | Reservation | 997 |
| Standard_D4s_v5 | Linux PAYG | Consumption | 0.192 |
| Standard_D4s_v5 | Windows PAYG | Consumption | 0.376 |
| Standard_D4s_v5 | Windows | DevTestConsumption | 0.192 |
| Standard_D4s_v5 | Spot Linux | Consumption | 0.040531 |
| Standard_D4s_v5 | Spot Windows | Consumption | 0.079374 |
| Standard_D4s_v5 | Low Priority Linux | Consumption | 0.0384 |
| Standard_D4s_v5 | Low Priority Windows | Consumption | 0.15 |
| Standard_D4s_v5 | 1-year reservation (total) | Reservation | 1038 |
| Standard_D4s_v5 | 3-year reservation (total) | Reservation | 1993 |
| B2s | Linux PAYG | Consumption | 0.0416 |
| B2s | Windows PAYG | Consumption | 0.0496 |
| B2s | Windows | DevTestConsumption | 0.0416 |

Savings plan (D4s_v5 Linux Consumption row, `savingsPlan`): 1 Year 0.1316736/h, 3 Years 0.0883584/h.

Gotchas:
- Windows Spot and Low Priority rows use the Windows `productName`, so a Linux filter that omits `productName` will pick them up.
- Linux Spot/Low Priority rows use the non-Windows `productName` (`Virtual Machines Dsv5 Series`), so exclude them with `skuName eq 'Standard_D4s_v5'` (exact).
- B2s Linux row: `productName` is `Virtual Machines BS Series`, not `Dsv5`.
- Reservation rows have `reservationTerm` = `1 Year` / `3 Years`.

---

## 2. Azure App Service (Linux Premium v3)

Filter P0v3 Linux (verified: 1 PAYG row):
```
serviceName eq 'Azure App Service' and armRegionName eq 'eastus' and productName eq 'Azure App Service Premium v3 Plan - Linux' and skuName eq 'P0v3' and type eq 'Consumption'
```
Filter P1v3 Linux (verified: 1 PAYG row):
```
serviceName eq 'Azure App Service' and armRegionName eq 'eastus' and productName eq 'Azure App Service Premium v3 Plan - Linux' and skuName eq 'P1 v3' and type eq 'Consumption'
```

- serviceName: `Azure App Service`
- productName: `Azure App Service Premium v3 Plan - Linux` (Windows is `Azure App Service Premium v3 Plan`, no suffix)
- skuName: `P0v3` ; `P1 v3` (with space)
- meterName: `P0v3 App`; `P1 v3 App`
- unitOfMeasure: `1 Hour`
- tierMinimumUnits: `0`

eastus Linux prices (per hour):

| Plan | Consumption | DevTestConsumption | Savings plan 1y / 3y (per h) | Reservation 1y / 3y (total) |
|---|---|---|---|---|
| P0v3 | 0.0775 | 0.0736 | 0.058125 / 0.042625 | 443 / 920 |
| P1 v3 | 0.155 | 0.113 | 0.11625 / 0.08525 | 885 / 1839 |

Gotchas:
- `skuName eq 'P1v3'` (no space) returns 0 items. Use `'P1 v3'`.
- The "App Service Premium Plan" (v1/v2) and `P1mv3` / `P1v4` skuNames are separate; do not match them with `contains`.
- Linux `productName` for v3 has the `- Linux` suffix; without it you get Windows prices.

---

## 3. Azure Functions (Consumption)

Filter (verified: 4 rows):
```
serviceName eq 'Functions' and armRegionName eq 'eastus' and productName eq 'Functions' and skuName eq 'Standard'
```

- serviceName: `Functions`
- productName: `Functions` (`Flex Consumption` and `Premium Functions` are separate products, excluded)
- skuName: `Standard`
- meterNames: `Standard Total Executions` (unitOfMeasure `10`, i.e. per 10 executions), `Standard Execution Time` (unitOfMeasure `1 GB Second`)

| meterName | tierMinimumUnits | retailPrice |
|---|---|---|
| Standard Total Executions | 0 | 0.0 |
| Standard Total Executions | 100000 | 0.000002 (per 10 executions = $0.20 per million) |
| Standard Execution Time | 0 | 0.0 |
| Standard Execution Time | 400000 | 0.000016 per GB-second |

Tier reading: `tierMinimumUnits` 100000 `Total Executions` units = 1,000,000 executions (units are 10 each), and 400000 GB-s for execution time. The free tiers are the 0-price rows. **[unconfirmed]** against docs: the "first 1M executions free" / "400,000 GB-s free" reading is inferred from tier values.

Gotcha: unitOfMeasure for executions is `10`, not `1`. Scale accordingly.

---

## 4. Azure SQL Database (vCore, General Purpose)

Compute filter (verified: 2 identical rows, same `meterId`):
```
serviceName eq 'SQL Database' and armRegionName eq 'eastus' and productName eq 'SQL Database Single/Elastic Pool General Purpose - Compute Gen5' and skuName eq '2 vCore' and meterName eq 'vCore'
```
Storage filter (verified: 1 row):
```
serviceName eq 'SQL Database' and armRegionName eq 'eastus' and productName eq 'SQL Database Single/Elastic Pool General Purpose - Storage' and skuName eq 'General Purpose' and meterName eq 'General Purpose Data Stored'
```

- serviceName: `SQL Database`
- Compute: productName `SQL Database Single/Elastic Pool General Purpose - Compute Gen5`; skuName `2 vCore` (vCore count is in skuName, e.g. `32 vCore`); meterName `vCore`; unitOfMeasure `1 Hour`
- Storage: productName `SQL Database Single/Elastic Pool General Purpose - Storage`; skuName `General Purpose`; meterName `General Purpose Data Stored`; unitOfMeasure `1 GB/Month`

eastus prices:
- Gen5 GP compute, 2 vCore: **0.304434 /h** (Consumption, tierMinimumUnits 0)
- Gen5 GP zone-redundant compute, 2 vCore: skuName `2 vCore Zone Redundancy`, meterName `Zone Redundancy vCore`, **0.18266 /h** **[unconfirmed]**. It is lower than the non-ZR price, which is unexpected; verify before using.
- GP storage: **0.115 /GB-month** (tierMinimumUnits 0)
- GP storage zone redundancy: meterName `General Purpose Zone Redundancy Data Stored`, 0.23 /GB-month

**License [unconfirmed]**: the eastus `SQL Database` rows (348 returned, all of serviceName `SQL Database`) contain no license meter (no productName, skuName or meterName containing `License`). The API therefore does not show a separate license line. The 0.304434 `vCore` price may be compute-only (Azure Hybrid Benefit style) or may include the license; the API does not say. Compare with other tiers in the same listing: DC-Series 2 vCore is 0.609 and Business Critical 2 vCore is 0.60887. Confirm against the calculator before treating 0.304434 as a full license-included price.

Gotchas:
- Zone-redundant 2 vCore is exactly 0.6 × 0.304434 (0.18266). Treat it as a ratio fact, not an explanation. Whether it is a surcharge or a replacement price is **[unconfirmed]**.
- `General Purpose Data Stored - Free` (0.0, free tier, meterName contains `- Free`) is in the same product. Exclude it with exact `meterName eq 'General Purpose Data Stored'`.
- `General Purpose IO Rate Operations` (0.2 per 1M) exists in the storage product. Not needed unless IO is modeled.
- Serverless (`SQL Database General Purpose - Serverless - Compute Gen5`) is a separate productName.

---

## 5. Azure Database for PostgreSQL Flexible Server (compute and storage)

Compute filter (verified: 1 row):
```
serviceName eq 'Azure Database for PostgreSQL' and armRegionName eq 'eastus' and productName eq 'Azure Database for PostgreSQL Flexible Server General Purpose Ddsv5 Series Compute' and skuName eq '2 vCore' and meterName eq 'vCore'
```
Storage filter (verified: 1 row):
```
serviceName eq 'Azure Database for PostgreSQL' and armRegionName eq 'eastus' and productName eq 'Azure Database for PostgreSQL Flex Server Storage' and skuName eq 'Storage' and meterName eq 'Storage Data Stored'
```

- serviceName: `Azure Database for PostgreSQL`
- Compute productName: `Azure Database for PostgreSQL Flexible Server General Purpose Ddsv5 Series Compute` (other series: `Dsv6`, `Dasv6`, `Dadsv5`, `Edsv5`, `Burstable BS Series` etc.; the series is in productName); skuName `2 vCore`; meterName `vCore`; unitOfMeasure `1 Hour`
- Storage productName: `Azure Database for PostgreSQL Flex Server Storage` (note `Flex Server`, not `Flexible Server`); skuName `Storage`; meterName `Storage Data Stored`; unitOfMeasure `1 GB/Month`

eastus prices:
- GP Ddsv5 2 vCore: **0.178 /h**
- Storage: **0.115 /GB-month**

Gotchas:
- `productName eq 'Azure Database for PostgreSQL Flexible Server'` (exact) returns 0 items. Compute and storage use different productNames.
- Single Server (`Azure Database for PostgreSQL Single Server ...`) is retired-style legacy; separate productNames.
- `Azure Cosmos DB for PostgreSQL` and `Azure HorizonDB` are different products under other serviceNames or productNames; do not match them with `contains`.
- Burstable (`Burstable BS Series`, `B2S`/`B20ms`) and `Burstable Basv2` are separate series.

---

## 6. Azure Cosmos DB (request units and storage)

RU filter (verified: 1 row):
```
serviceName eq 'Azure Cosmos DB' and armRegionName eq 'eastus' and productName eq 'Azure Cosmos DB' and skuName eq 'RUs' and meterName eq '100 RU/s'
```
Storage filter (verified: 1 row):
```
serviceName eq 'Azure Cosmos DB' and armRegionName eq 'eastus' and productName eq 'Azure Cosmos DB' and skuName eq 'RUs' and meterName eq 'Data Stored'
```

- serviceName: `Azure Cosmos DB`
- productName: `Azure Cosmos DB`
- skuName: `RUs` (provisioned throughput, standard single-region write)
- RU meterName: `100 RU/s`, unitOfMeasure `1/Hour` (so per 100 RU/s per hour)
- Storage meterName: `Data Stored`, unitOfMeasure `1 GB/Month`

eastus prices:
- Provisioned: **0.008 per 100 RU/s per hour** (= 0.08 per 1000 RU/s per hour). Example: 400 RU/s = 4 × 0.008 = 0.032/h.
- Storage: **0.25 /GB-month**

Other skuNames under the same productName (not used by default):
- `Free Tier` (100 RU/s 0.0 and Data Stored 0.0, free account tier): exclude.
- `mRUs` (`100 Multi-master RU/s` 0.016/h, `Data Stored` 0.25): multi-region write.
- `RUm` (`1000 RU/m`, 0.002688/h; `Data Stored` 0.25): meaning **not determined** from the API (the unit `1000 RU/m` is the only clue). Not used.
- `productName eq 'Azure Cosmos DB autoscale'` (`AP1`–`AP4`, `100 RUs`/`Entry Price`): separate autoscale product.

Gotcha: `unitOfMeasure` for RU is `1/Hour` for 100 RU/s. Unit scaling is easy to get wrong by 100×.

---

## 7. Azure Cache for Redis and Azure Managed Redis

Both exist in the API. They share `serviceName` `Redis Cache`, distinguished by `productName`.

**Azure Cache for Redis (classic)**: productNames `Azure Redis Cache Basic`, `Azure Redis Cache Standard`, `Azure Redis Cache Premium`, `Azure Redis Cache Enterprise`, `Azure Redis Cache Enterprise Flash`, `Azure Redis Cache Isolated`.

Filter (verified: 1 row):
```
serviceName eq 'Redis Cache' and armRegionName eq 'eastus' and productName eq 'Azure Redis Cache Standard' and skuName eq 'C1' and meterName eq 'C1 Cache'
```
- skuName: `C0`, `C1`, `P1`, ... (tier size); meterName `C1 Cache`, unitOfMeasure `1 Hour`, tierMinimumUnits `0`
- eastus: Standard C1 **0.138 /h**; Basic C1 **0.055 /h**; Premium P1 **0.555 /h** (`P1 Cache`)
- Each classic SKU also has a `<SKU> Cache Instance` meter at exactly half the `<SKU> Cache` price: Standard C1 `C1 Cache Instance` 0.069 (vs 0.138), Standard C0 0.0275 (vs 0.055), Premium P1 `P1 Cache Instance` 0.277 (vs 0.555). The API does not say what an "instance" is. Do not sum both meters for one SKU, or the cost is double-counted.

**Azure Managed Redis**: confirmed present in the eastus API under the same `Redis Cache` serviceName as classic Redis. productNames `Azure Managed Redis - Balanced`, `Azure Managed Redis - Compute Optimized`, `Azure Managed Redis - Memory Optimized`, `Azure Managed Redis - Flash Optimized`.

Filter (verified: 3 rows, 1 Consumption + 2 Reservation):
```
serviceName eq 'Redis Cache' and armRegionName eq 'eastus' and productName eq 'Azure Managed Redis - Balanced' and skuName eq 'B1'
```
- skuName: `B1`, `B5`, ... (`B0`–`B700`); meterName `B1 Cache Instance`; unitOfMeasure `1 Hour`
- eastus Balanced B1: **0.032 /h** (Consumption). Reservation rows: `reservationTerm` `1 Year` = 182 and `3 Years` = 378 (total term price, `1 Hour` unit: same gotcha as VMs).
- Memory Optimized M10 (`M10 Cache Instance`): **0.216 /h** (Consumption).

Gotcha: Azure Managed Redis `skuName` values are `B*`, `X*`, `M*`, `A*`, not `C*`/`P*`. `productName eq 'Azure Cache for Redis'` will not find Managed Redis.

---

## 8. Azure Service Bus

Filter (verified: 4 Standard messaging operation rows):
```
serviceName eq 'Service Bus' and armRegionName eq 'eastus' and skuName eq 'Standard' and meterName eq 'Standard Messaging Operations'
```
- serviceName: `Service Bus`
- productName: `Service Bus` (all rows)
- skuName: `Standard`, `Premium`, `Basic` (per tier)
- meterNames: `Standard Base Unit` (1/Hour, 0.013441, and 1/Month, 10.0), `Standard Messaging Operations` (unitOfMeasure `1M`), `Premium Messaging Unit` (skuName `Premium`, `1/Hour`, 0.9275), `Basic Messaging Operations` (`1M`, 0.05), `Standard Brokered Connection`, `Geo Replication Zone 1 Data Transfer` (1 GB), `Hybrid Connections`, `WCF Relay`

`Standard Messaging Operations` tiers (per 1M):

| tierMinimumUnits (M) | retailPrice |
|---|---|
| 0 | 0.0 |
| 13 | 0.8 |
| 100 | 0.5 |
| 2500 | 0.2 |

Interpretation: first 13M operations free (inferred from values, consistent with the commonly cited 13M included tier; not checked against docs).

Gotchas:
- `Standard Base Unit` has both `1/Hour` (0.013441) and `1/Month` (10.0) rows. Pick the unit that matches the model; they are the same charge in different units.
- Premium `Messaging Unit` meter is `Premium Messaging Unit`, not `Standard`.

---

## 9. Blob Storage (hot / cool / archive; LRS / ZRS / GRS)

Filter used for storage data (verified: 3 tier rows for Hot LRS Data Stored):
```
serviceName eq 'Storage' and armRegionName eq 'eastus' and productName eq 'General Block Blob v2' and skuName eq 'Hot LRS' and meterName eq 'Hot LRS Data Stored'
```
- serviceName: `Storage`
- productName: `General Block Blob v2` (non-hierarchical-namespace). Hierarchical namespace (ADLS Gen2) uses `General Block Blob v2 Hierarchical Namespace` (different prices; not used here). Legacy `Blob Storage` productName has the same Hot LRS data tiers (0.0208 / 0.019968 at 51200 / 0.019136 at 512000) and similar ops meters (`Hot LRS Write Operations` 0.05, `Hot Read Operations` 0.004); it is not used here.
- skuName: tier + redundancy, e.g. `Hot LRS`, `Hot ZRS`, `Hot GRS`, `Hot RA-GRS`, `Hot GZRS`, `Hot RA-GZRS`, `Cool LRS`, `Cool ZRS`, `Cool GRS`, `Cool RA-GRS`, `Cool GZRS`, `Cool RA-GZRS`, `Cold ...` (same set), `Archive LRS`, `Archive GRS`, `Archive RA-GRS`. `Archive ZRS` is **not offered** (no rows).
- meterNames (data): `<skuName> Data Stored` (unit `1 GB/Month`); `Cool/Cold/Archive ... Data Retrieval` (unit `1 GB`); `Archive Priority Data Retrieval` (`1 GB`).
- meterNames (ops): `... Write Operations`, `... Read Operations`, `All Other Operations`, `List and Create Container Operations`, `Archive Priority Read Operations` (unit `10K`).

Note: meter names are not consistent. Hot LRS reads are `Hot Read Operations` (no `LRS`), Hot ZRS reads are `Hot ZRS Read Operations`. Filter on `skuName` and meter-name `contains` carefully; prefer `skuName eq` plus `meterName eq` once you have checked the exact name.

eastus prices, `General Block Blob v2`, tier 0 rows (per GB-month unless stated; ops per 10K):

| Tier / redundancy | Data stored | Write ops | Read ops | Other ops | Retrieval (per GB) |
|---|---|---|---|---|---|
| Hot LRS | 0.0208 | 0.05 | 0.004 | 0.004 | n/a |
| Hot ZRS | 0.026 | 0.0625 | 0.004 | 0.004 | n/a |
| Hot GRS | 0.0458 | 0.1 | 0.004 | 0.004 | n/a |
| Hot RA-GRS | 0.0589 | 0.1 | 0.004 | 0.004 | n/a |
| Hot GZRS | 0.0468 | 0.1175 | 0.004 | 0.004 | n/a |
| Hot RA-GZRS | 0.0585 | n/a | 0.004 | 0.004 | n/a |
| Cool LRS | 0.0152 | 0.1 | 0.01 | n/a | 0.01 |
| Cool ZRS | 0.019 | 0.1 | 0.01 | n/a | 0.01 |
| Cool GRS | 0.0334 | 0.2 | 0.01 | n/a | 0.01 |
| Cool RA-GRS | 0.0425 | 0.2 | 0.01 | n/a | 0.01 |
| Cool GZRS | 0.0342 | 0.2 | 0.01 | n/a | 0.01 |
| Cool RA-GZRS | 0.04275 | n/a | 0.01 | n/a | 0.01 |
| Cold LRS | 0.0036 | 0.18 | 0.1 | n/a | 0.03 |
| Cold ZRS | 0.004 | 0.2 | 0.1 | n/a | 0.03 |
| Archive LRS | 0.00099 | 0.1 | 5.0 (read) | n/a | 0.02 (standard), 0.1 (priority) |
| Archive GRS | 0.00299 | 0.21 | 5.0 | n/a | 0.02, 0.1 priority |
| Archive RA-GRS | 0.00299 | 0.21 | 5.0 | n/a | 0.02, 0.1 priority |

Per-row notes: Archive priority read ops are 50.0 per 10K. Other `n/a` cells: no row with that exact meter name was found in the API output. Do not use the table for these; query directly.

tierMinimumUnits behaviour (data stored, Hot LRS): tier rows at 0 (0.0208), 51200 GB (0.019968) and 512000 GB (0.019136). That is 50 TB and 500 TB boundaries. Same pattern for other hot redundancies (e.g. Hot GZRS 0.0468 with extra tiers). Operations are untiered (`tierMinimumUnits` 0).

Gotchas:
- `Cold` tier exists in the API (not just cool/archive); include it if you need it.
- `Turbo LRS` skuName also present; not needed.
- Tiered data-stored meters share one `meterName` and `skuName` across rows (e.g. three `Hot LRS Data Stored` rows at tier 0, 51200, 512000). Read all of them and apply the tier logic; a `meterName eq` filter alone returns all three.

---

## 10. Azure Front Door (Standard)

Filter (verified: 1 row):
```
serviceName eq 'Azure Front Door Service' and armRegionName eq 'Zone 1' and productName eq 'Azure Front Door' and skuName eq 'Standard' and meterName eq 'Standard Base Fees'
```
- serviceName: `Azure Front Door Service`
- armRegionName: **not `eastus`**. Front Door meters are per billing zone: `Zone 1` through `Zone 8`. Filtering `armRegionName eq 'eastus'` returns 0 rows. Which zone applies to eastus **[unconfirmed]** (zone 1 is the likely North America zone; not verified against the API or docs).
- productName: `Azure Front Door` and `Azure Front Door Service`. Both carry skuName `Standard`. Evidence for the split: `Standard Base Fees` (35/month) and `Standard Edge Actions Base Fee` exist only under `Azure Front Door` (alongside `Premium Base Fees`). `Azure Front Door Service` has no base-fee meter. This suggests `Azure Front Door` holds the Standard/Premium meters, but which set is the Standard eastus price is **[unconfirmed]**.
- skuName: `Standard`

Zone 1 values (productName `Azure Front Door`, skuName `Standard`):
- Base fee: meterName `Standard Base Fees`, unit `1/Month`, **35.0 /month**
- Requests: `Standard Requests`, unit `10K`, **0.009 per 10K** (tier 0), 0.00729 from 100000 units, 0.0081 from 25000, 0.006561 from 500000 (tiers in 10K units)
- Data transfer out: `Standard Data Transfer Out`, unit `1 GB`, **0.0825 /GB** (tier 0), 0.065002 from 10000 GB, 0.056001 from 50000 GB, 0.014083 from 150000 GB, 0.00693 from 500000 GB, 0.005742 from 1000000 GB, 0.005404 from 5000000 GB **[unconfirmed]** that the 150000 GB step (0.014083) is intended; it is a large drop from the 50000 GB step.
- Data transfer in: `Standard Data Transfer In` 0.02 /GB (productName `Azure Front Door`) **[unconfirmed]**: `Azure Front Door Service` shows 0.01 for the same meter name.

Other productName (`Azure Front Door Service`, Zone 1, Standard) rows: `Standard Data Transfer Out` 0.17 /GB (tier 0), 0.15 from 10000, 0.13 from 50000; `Standard Bot Protection Ruleset` 20/month; `Standard Default Ruleset` 20/month; `Standard Custom Domain` 5/month; `Standard Policy` 5/month; `Standard Overage Routing Rules` 0.012/h. **[unconfirmed]** which set applies to Front Door Standard versus Classic or Premium; do not mix without checking.

Gotchas:
- `Standard Requests` unitOfMeasure is `10K` (requests per 10,000), with tiers in 10K units.
- Front Door egress is billed here, separately from the Bandwidth meters.

---

## 11. Load Balancer (Standard)

Filter (verified: 1 row):
```
serviceName eq 'Load Balancer' and armRegionName eq 'Global' and productName eq 'Load Balancer' and skuName eq 'Standard' and meterName eq 'Standard Data Processed'
```
- serviceName: `Load Balancer`
- armRegionName: **`Global`** (not `eastus`). `armRegionName eq 'eastus'` returns 0 rows for this service.
- productName: `Load Balancer`
- skuName: `Standard`; `Gateway` skuName is separate (gateway LB)
- meterNames: `Standard Data Processed` (unit `1 GB`), `Standard Data Processed - Free` (0.0, tier 0, exclude), `Standard Included LB Rules and Outbound Rules` (unit `1 Hour`), `Standard Overage LB Rules and Outbound Rules` (unit `1/Hour`), `Standard Included LB Rules and Outbound Rules - Free` (0.0)

Values (Global rows, `Standard`):
- Data processed: **0.005 /GB**
- Included rules: **0.025 /h**
- Overage rules: **0.01 /h**

Gotchas:
- The `armRegionName eq 'Global'` filter returns 6 rows in the fixture after narrowing; the wider `serviceName` query returns other regional rows (`US Gov`, `attatlanta1`, etc.) with different prices (e.g. 0.006 for Data processed in some rows). Use `armRegionName eq 'Global'`.
- Rule-counting semantics (how many rules are "included") **[unconfirmed]**: the API does not state it.

---

## 12. Application Gateway v2

Filter (verified: 1 row):
```
serviceName eq 'Application Gateway' and armRegionName eq 'eastus' and productName eq 'Application Gateway Standard v2' and skuName eq 'Standard' and meterName eq 'Standard Fixed Cost'
```
- serviceName: `Application Gateway`
- productName: `Application Gateway Standard v2`; WAF is `Application Gateway WAF v2` (fixed cost 0.36/h, separate product)
- skuName: `Standard`
- meterNames: `Standard Fixed Cost` (unit `1/Hour`), `Standard Capacity Units` (unit `1/Hour`)

eastus prices (per hour):
- Standard v2 fixed cost: **0.2 /h**
- Standard v2 capacity unit: **0.008 /h** (per capacity unit; billing uses the greater of CU counts; not modeled in API)

Gotchas:
- Basic v2 (`Application Gateway Basic v2`, `Basic Fixed Cost` 0.0225/h) and Application Gateway for Containers are separate products.
- `Confidential Compute Fixed Cost` is a separate skuName; exclude.
- Capacity unit count is an input, not in the API.

---

## 13. Internet egress (Bandwidth)

Filter (verified: 5 tier rows):
```
serviceName eq 'Bandwidth' and armRegionName eq 'eastus' and productName eq 'Bandwidth - Routing Preference: Internet' and skuName eq 'Standard' and meterName eq 'Standard Data Transfer Out'
```
- serviceName: `Bandwidth`
- productName: `Bandwidth - Routing Preference: Internet` (used in the filter above). The same serviceName also has `Rtn Preference: MGN` (Microsoft global network routing), with a different tier table (see below). **Which routing preference is the default for a new VM or Front Door egress path is [unconfirmed]**: the API does not state it, and docs were not fetched in this run (the task restricted network use to the price query). Pick deliberately; both are documented.

MGN tiers for comparison (`productName eq 'Rtn Preference: MGN' and skuName eq 'Standard' and meterName eq 'Standard Data Transfer Out'`, eastus):

| tierMinimumUnits (GB) | MGN retailPrice | Internet retailPrice |
|---|---|---|
| 0 | 0.0 | 0.0 |
| 100 | 0.087 | 0.08 |
| 10335 (MGN) / 10100 (Internet) | 0.083 | 0.065 |
| 51295 (MGN) / 50100 (Internet) | 0.07 | 0.06 |
| 153695 (MGN) / 150100 (Internet) | 0.05 | 0.04 |
| 512095 (MGN) | 0.05 | n/a |

The MGN table is the one usually published for Azure Microsoft-network egress, but that match is from memory, not from the API **[unconfirmed]**.
- skuName: `Standard`
- meterName: `Standard Data Transfer Out`; unitOfMeasure `1 GB`

Tiers (per GB, eastus):

| tierMinimumUnits (GB) | retailPrice |
|---|---|
| 0 | 0.0 (first 100 GB free, inferred) |
| 100 | 0.08 |
| 10100 | 0.065 |
| 50100 | 0.06 |
| 150100 | 0.04 |

Interpretation: free first 100 GB, then tiered. The `0` row (free) and the 100 GB boundary match the commonly cited free allowance, but this is inferred from tier values; docs were not checked **[unconfirmed]**.

Gotchas:
- `Rtn Preference: MGN` and `China` rows are in the same `serviceName`; the `productName` filter selects one routing preference. Pick the routing preference deliberately (see above).
- `Standard Inter-Region Data Transfer` and `Standard Inter-Availability Zone Data Transfer` are other meters; not internet egress.

---

## Fixtures

Trimmed copies of the real items are in `tests/estimator/fixtures/` (each file has `source`, `filter` and `Items` keys; `Items` are unmodified API rows, savingsPlan fields kept):

- `tests/estimator/fixtures/virtual_machines.json` (Linux, Windows, Spot, Low Priority, DevTest, Reservation, B-series)
- `tests/estimator/fixtures/app_service.json` (P0v3 and P1 v3, Linux and Windows)
- `tests/estimator/fixtures/functions.json` (Consumption and other Functions rows)
- `tests/estimator/fixtures/azure_sql.json` (GP Gen5 compute and GP storage)
- `tests/estimator/fixtures/postgresql_flexible.json` (GP Ddsv5 compute and Flex Server storage)
- `tests/estimator/fixtures/cosmos_db.json` (Azure Cosmos DB and autoscale)
- `tests/estimator/fixtures/redis.json` (classic and Azure Managed Redis Balanced)
- `tests/estimator/fixtures/service_bus.json`
- `tests/estimator/fixtures/blob_storage.json` (General Block Blob v2, all tiers)
- `tests/estimator/fixtures/front_door.json` (Zone 1, Standard)
- `tests/estimator/fixtures/load_balancer.json` (Global, Standard)
- `tests/estimator/fixtures/application_gateway.json` (Standard v2 and WAF v2)
- `tests/estimator/fixtures/bandwidth.json` (Internet egress and MGN exclusion rows)

## Summary of what was not confirmed

- Bandwidth: default routing preference (MGN vs Internet); the egress tier boundaries and free allowance.
- SQL: whether 0.304434 `vCore` (2 vCore GP Gen5) includes the license; no license meter exists in the eastus API rows. Zone-redundant price is exactly 0.6 × the non-ZR price; its meaning is unknown.
- Front Door: which productName (`Azure Front Door` vs `Azure Front Door Service`) and which zone (`Zone 1` assumed) is the Standard eastus price; Standard data-transfer-in differs between productNames.
- Cosmos `RUm` (1000 RU/m) meaning: not determined.
- Redis classic `<SKU> Cache Instance` meaning (always half the `Cache` price).
- All tier interpretations (inferred from values; docs not checked).
- Load Balancer rule-counting semantics.
