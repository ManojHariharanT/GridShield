# GridShield | Team demonstration

## Start on Windows

1. Extract the entire ZIP to a new folder. Keep your older project separate.
2. Use 64-bit Python 3.11 or 3.12 and double-click START_WINDOWS.bat. The first run downloads dependencies. Keep the terminal open. If the browser does not open, visit http://127.0.0.1:8000 after the server starts.
3. Wait for “System ready”. Double-click VERIFY_WINDOWS.bat in the same folder. Expect three preprocessing checks and ten prediction checks to pass. For installation problems, see README.md. If Windows blocks a library, ask your administrator to approve it or use an approved machine.
4. Stop the server with Ctrl+C when finished. The app runs locally. The Colab notebook is separate and is unnecessary for the demo.

## A two-minute walkthrough

**Presenter 1 — purpose.** “Which meters should a utility check first? GridShield uses daily electricity readings to help staff choose accounts for review. A meter fault or a change in occupancy could also explain an unusual pattern.”

**Presenter 2 — method.** “We align 1,034 readings by date, handle gaps and calculate 11 usage statistics. A neural network learns 64 values describing how demand changes over time. XGBoost combines all 75 inputs into a score. The model raises an alert at about 60.5%.” The score is a screening signal, not the probability that a customer committed theft.

**Presenter 3 — live examples.** Click A, B and C in order. All three use the same prediction endpoint as a file upload. The app replaces each example's identifier before scoring.

| Case | Expected score | What to explain |
|---|---:|---|
| A | 32.7% | No alert. The dataset labels this example normal. |
| B | 76.5% | Review recommended. Read the main factor aloud. Check the meter history before taking action. |
| C | 46.7% | No alert despite a theft label. This is a false negative. |

Try changing the last 30 days of case B in the simulator. Explain that this is a hypothetical change. Download the original result as JSON. To try another record, upload samples/real/theft_consumer_5.csv and expect 73.8%.

## What the numbers mean

The ten bundled examples check software consistency. All ten reproduced the stored decisions, scores and explanation sums within tolerance. Five normal cases and two theft cases were classified correctly. The missed cases were theft consumers 1, 3 and 4. This small balanced set cannot estimate field performance.

Use the revised Paper 56 results for the full test set. Among 8,475 accounts, the model flagged 267 theft cases and 756 normal cases. It missed 456 theft cases and correctly cleared 6,996 normal accounts. Precision was 26.10%, recall 36.93%, F1 0.3058, ROC AUC 0.7287 and average precision 0.2397. Accuracy of 85.70% alone is misleading because most accounts are normal. These figures come from the paper. The full dataset was unavailable for a fresh run.

**If asked why this model needs more work**, explain that the class-weighted alternative achieved higher average precision (0.2764). Compare both models across repeated training runs, tune on validation data only and evaluate the selected version on independent data before any field pilot. The SGCC results do not establish performance in India.
