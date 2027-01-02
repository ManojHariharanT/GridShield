# Model architecture

The input is one sequence of shape (1,034, 1). In V1, each date is scaled by its exported multiplier and offset. Two bidirectional LSTM blocks use 64 and 32 units per direction with layer normalisation. A trainable projection, position-specific bias, tanh and time-axis softmax produce attention weights. Summing hidden vectors weighted by these values leaves 64 numbers. The deployed encoder ends at the layer named attention. The dense training head is bypassed.

XGBoost receives these 64 values and the eleven statistics in the original order. SMOTE-Tomek was applied during training. At inference the model uses the first 26 boosting rounds, derived from the zero-based best iteration plus one. The original threshold is 0.6050083041191101. Scores equal to the threshold raise an alert.

Native TreeSHAP uses the identical tree range. The sum of the first 64 contributions represents temporal behaviour, followed by eleven individual statistics. Adding all contributions to the base margin should reproduce the output margin within numerical tolerance. These values are in log-odds. A contribution of 0.2 cannot be read as a 20 percentage point increase. The global table averages absolute grouped contributions over 8,475 exported examples.

## Prediction workflow

```mermaid
flowchart LR
 A[Validated meter row] --> B[Clip and fill]
 A --> M[Raw missing ratio]
 B --> S[Scale by date]
 B --> F[Usage statistics]
 S --> L[Bi-LSTM and attention]
 L --> X[75 inputs to XGBoost]
 F --> X
 M --> X
 X --> Y[Screening score]
 Y --> R[Compare with configured threshold]
 X --> H[Grouped TreeSHAP in log-odds]
 R --> V[Result and optional case]
 H --> V
```

## Bundle validation

The V1 manifest includes SHA-256 hashes of the original H5, Keras archive, tree JSON and configuration. The service checks file integrity, feature dimensions, input dates and a probe prediction before loading. The retained Keras archive is a backup. The original training metadata lists a different XGBoost release. The verified Windows runtime stays pinned to 3.2.0.

For local trusted candidates, see [model training](MODEL_TRAINING.md). A local manifest detects mismatched files. Authenticity still depends on who can write the trusted folder.
