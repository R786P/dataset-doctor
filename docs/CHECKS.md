# Checks and scoring

This page documents exactly what DatasetDoctor reports, so a score can be
audited instead of trusted.

## Column kinds

| Kind | Rule |
| --- | --- |
| `boolean` | pandas bool dtype |
| `numeric` | pandas numeric dtype |
| `datetime` | datetime dtype, or ≥50% of sampled strings contain a date pattern and ≥80% parse |
| `categorical` | short strings, codes, numeric-looking strings, low cardinality |
| `text` | average sampled length ≥ 40 characters |
| `unknown` | column has no non-null values |

Short numeric strings (`1`–`6` digits) are treated as categorical, not dates or
numbers, because they are usually IDs or codes.

## Quality checks

### Missing values

- Per column: `missing`, `missing_pct`.
- Dataset: `total_missing_pct = missing cells / (rows × columns)`.
- All-empty columns are dropped by the loader before profiling.

### Duplicates

- `duplicate_rows = frame.duplicated().sum()`.
- `duplicate_pct = duplicate_rows / rows`.

### Constant columns

A column with non-null values but at most one unique value. Carries no signal.

### High cardinality

A categorical/text column where:

```text
unique >= HIGH_CARDINALITY_MIN (20)
and unique / non_null >= HIGH_CARDINALITY_RATIO (0.50)
```

### ID-like columns

```text
non_null >= 20
and unique >= 20
and unique / non_null >= 0.98
```

ID-like columns are useful for joins, harmful as features. With a target they
are reported as potential leakage.

### Outliers

For numeric columns with a non-zero IQR:

```text
lower = Q1 - 1.5 × IQR
upper = Q3 + 1.5 × IQR
outlier_pct = values outside [lower, upper] / non-null values
```

A column is shown in recommendations when `outlier_pct >= 5%`.

### Correlation

Absolute Pearson correlation for numeric column pairs at or above
`CORRELATION_THRESHOLD` (default `0.90`), limited to the top 10 pairs.

## Privacy checks

Detection uses column-name tokens **and** value patterns on up to 200 non-null
values.

| Type | Signal |
| --- | --- |
| `email` | name tokens, email regex |
| `phone` | name tokens, 10-digit Indian mobile, international `+` numbers |
| `name` | name tokens |
| `address` | address/city/state/zip/pincode/lat/long tokens |
| `government_id` | Aadhaar/PAN/SSN/passport/license tokens, 12-digit groups, PAN regex |
| `financial` | card/account/IBAN tokens, 13–19 digit numbers passing Luhn |
| `date_of_birth` | dob/birth tokens |
| `ip_address` | IP tokens, IPv4 regex (2+ hits) |
| `uuid` | UUID regex |

Masking examples:

| Type | Input | Output |
| --- | --- | --- |
| email | `alice@example.com` | `a***@example.com` |
| phone | `9876543210` | `***10` |
| card | `4111 1111 1111 1111` | `**** **** **** 1111` |
| government ID | `1234 5678 9012` | `XXXX XXXX 9012` |
| IPv4 | `192.168.1.10` | `192.***.***.10` |
| UUID | `123e4567-…-426614174000` | `123e…4000` |

## Formula injection

Cells starting with `=`, `+`, `-` or `@` are counted per column, excluding
plain numbers such as `-42`. Any hit produces a `critical` recommendation.

## Target analysis

A target is `regression` when it is numeric with more than 10 unique values;
otherwise it is `classification`.

Classification output includes:

- class counts and shares (top 20),
- `imbalance_ratio = largest class / smallest class`,
- `majority_pct`,
- `baseline_accuracy = largest class / labelled rows`.

Regression output includes mean, std, min and max.

## Leakage

| Signal | Severity |
| --- | --- |
| Column name contains the target name | warning |
| ID-like column | warning |
| `abs(corr(column, target)) >= 0.98` | critical |
| `abs(corr(column, target)) >= 0.90` | warning |

Correlation checks need at least 20 complete rows and a non-constant feature.

## Score

Each dimension starts at 100 and is clamped to `[0, 100]`.

```text
completeness     = 100 - total_missing_pct × 2
uniqueness       = 100 - duplicate_pct × 2 - id_like_columns × 2
type_quality     = 100 - constant_columns × 6 - high_cardinality × 3 - outlier_columns × 2
privacy          = 100 - pii_columns × 20
target_readiness = 100
                   - target_missing_pct × 1.5
                   - imbalance penalty (0 / 8 / 18 / 35)
                   - leakage penalty (0 / 15 / 40)
```

With no target, `target_readiness` is a neutral `75`.

```text
score = 0.25×completeness
      + 0.15×uniqueness
      + 0.20×type_quality
      + 0.15×privacy
      + 0.25×target_readiness
```

| Grade | Score |
| --- | --- |
| A | 85–100 |
| B | 70–84 |
| C | 55–69 |
| D | 40–54 |
| F | 0–39 |

### Worked example

`messy_customers.csv` (188 rows, 14 columns, 3.53% missing, 8 duplicates,
4 PII columns, 1 constant column, formula-like text):

| Dimension | Value | Weight | Contribution |
| --- | --- | --- | --- |
| Completeness | 93 | 0.25 | 23.25 |
| Uniqueness | 91 | 0.15 | 13.65 |
| Type quality | 85 | 0.20 | 17.00 |
| Privacy | 20 | 0.15 | 3.00 |
| Target readiness | 74 | 0.25 | 18.50 |
| **Total** | | | **75 (B)** |

## Recommendation codes

| Code | Severity | Meaning |
| --- | --- | --- |
| `csv_formula_risk` | critical | Cells may execute in a spreadsheet |
| `leakage_<column>` | critical | Near-perfect relationship with the target |
| `target_missing` | critical / warning | Target absent, or rows without labels |
| `duplicate_rows` | critical / warning | ≥50% duplicates is critical |
| `missing_values` | warning | Empty cells need an explicit strategy |
| `constant_columns` | warning | No signal |
| `high_cardinality` | warning | Too many categories for naive encoding |
| `id_like_columns` | warning | Identity, not a pattern |
| `pii_columns` | warning | Personal data present |
| `outliers` | warning | ≥5% outside the IQR fence |
| `class_imbalance` | warning | Largest class > 3× smallest |
| `correlated_features` | warning | Redundant numeric features |
| `small_dataset` | warning | Fewer than 100 rows |
| `no_target` | info | Quality-only run |
| `clean_dataset` | info | No blocking issues |
