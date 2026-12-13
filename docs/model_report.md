# Delivery-delay model report

## Goal
Estimate whether an order will be delivered late, using only information known when the order is placed (prediction time = order timestamp).

## Data
- Source: Kaggle DataCo Smart Supply Chain (180,519 rows, 53 columns). Licence to be confirmed on the Kaggle page.
- Target: `Late_delivery_risk` (1 = late). Equals "real shipping days > scheduled days" for every delivered order.
- Excluded: 7,754 cancelled and suspected-fraud rows (never delivered, source forces them to 0). 172,765 rows remain.
- Personal fields dropped before analysis (email, password, names, street, zipcode).

## Leakage prevention
Not used as inputs: Days for shipping (real), Delivery Status, shipping date, Order Status, and the target itself.

## Split
Time-based, grouped by Order Id (all rows of an order stay together).
- Train: 2015-01-01 to 2017-03-16
- Validation: 2017-03-16 to 2017-09-05
- Test: 2017-09-05 to 2018-01-31 (used once)

## Test results (late = positive class)
| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| Shipping-mode baseline | 0.697 | 0.886 | 0.539 | 0.671 | 0.746 |
| Mode + same-day noon rule | 0.725 | 0.895 | 0.588 | 0.710 | 0.774 |
| Gradient boosting (13 features) | 0.717 | 0.856 | 0.607 | 0.710 | 0.776 |

## Findings
- Shipping Mode explains almost all the signal (late rate: Standard 40%, Second Class 80%, First Class 100%).
- Same Day orders placed before 12:00 are never late and those placed from 12:00 are always late. Without order hour, gradient boosting falls back to baseline level (ROC-AUC 0.741).
- A two-rule approach matches gradient boosting (F1 0.710 for both). The other 11 features add no measurable signal.

## Limitations
- The public dataset looks partly artificial: First Class is always late, and the same-day cutoff is perfectly clean. Real supplier data would not behave this way.
- Rows per order drop from about 3.0 to 1.0 from October 2017, so order size features were not used.
- DataCo has customer orders, not vendor purchase orders. Vendors, production updates and tracking events in this project are synthetic.
- This is a prototype. Predictions are estimates, not guarantees, and a human decides.