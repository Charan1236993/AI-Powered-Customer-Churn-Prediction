# Dataset Source and Provenance

- **Dataset Name:** IBM Telco Customer Churn (`Telco-Customer-Churn.csv`)
- **Original Source URL:** https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/master/data/Telco-Customer-Churn.csv
- **Source Repository:** `IBM/telco-customer-churn-on-icp4d` (GitHub, branch `master`)
- **Downloaded Date (UTC):** 2026-12-23
- **Local File Path:** `05_Project_Source_Code/data/Telco-Customer-Churn.csv`
- **File Size:** `970,457` bytes
- **SHA-256 Checksum:** `16320C9C1EC72448DB59AA0A26A0B95401046BEF5D02FD3AEB906448E3055E91`

## Verified Dataset Profile

- **Dimensions:** `7,043` rows × `21` columns (`1` identifier, `19` predictive features, `1` target)
- **Duplicate `customerID` values:** `0`
- **Duplicate full rows:** `0`
- **Explicit NaN/null values:** `0`
- **Blank/whitespace `TotalCharges` values:** `11` rows — all `11` correspond to `tenure = 0` and `Churn = No`. During preprocessing, blank `TotalCharges` values are explicitly converted to `0.0` **only** when `tenure == 0` (otherwise rejected as invalid).
- **Target (`Churn`) distribution:**
  - `No`: `5,174` (`73.46%`)
  - `Yes`: `1,869` (`26.54%`)
- **Numeric ranges:**
  - `tenure`: `0` to `72`
  - `MonthlyCharges`: `18.25` to `118.75`
  - `TotalCharges` (non-blank): `18.80` to `8684.80`

## Usage Notes

- `customerID` (mapped internally to `customer_reference`) is **excluded** from model training and prediction features.
- `Churn` is the supervised training/evaluation target only and is **excluded** from prediction inputs.
- No quantitative business ML acceptance thresholds have been formally approved yet (`BRD Section 12`).
