# Paste this entire file into a new cell AFTER the hybrid XGBoost cell
# in GridShield_Colab_Rerun.ipynb. Requires its live variables.
import json, shutil, sys
from pathlib import Path
import numpy as np
import pandas as pd
import tensorflow as tf
import xgboost as xgb

export_dir = Path(WORK) / 'web_bundle'
export_dir.mkdir(exist_ok=True)
expected = ['mean','std','min','max','skewness','kurtosis','cv','rolling_7d_var_mean','peak_offpeak_ratio','zero_days_ratio','missing_ratio']
assert list(F.columns) == expected and E.shape[1] == 64 and H.shape[1] == 75
assert list(scaler.feature_names_in_) == list(date_cols), 'Scaler dates do not match'
assert not scaler.clip, 'Unexpected scaler configuration'
assert np.isfinite(train_global_median)
assert np.isfinite(main['Threshold'])
# Native exact TreeSHAP and probability use the same best-iteration tree range.
booster = clf_h.get_booster()
end = clf_h.best_iteration + 1
abs_sum = np.zeros(12, dtype='float64')
for start in range(0, len(te), 256):
    batch = H[te[start:start+256]]
    dm = xgb.DMatrix(batch, feature_names=booster.feature_names)
    sv = booster.predict(dm, pred_contribs=True, iteration_range=(0,end))
    margin = booster.predict(dm, output_margin=True, iteration_range=(0,end))
    np.testing.assert_allclose(sv.sum(axis=1), margin, atol=1e-3, rtol=1e-4)
    np.testing.assert_allclose(booster.predict(dm,iteration_range=(0,end)),pt_h[start:start+len(batch)],atol=1e-6,rtol=1e-5)
    grouped = np.column_stack([sv[:,:64].sum(axis=1),sv[:,64:75]])
    abs_sum += np.abs(grouped).sum(axis=0)
rank = sorted([{'name':k,'value':float(v/len(te))} for k,v in zip(['Bi-LSTM temporal embedding']+expected,abs_sum)], key=lambda r:r['value'],reverse=True)
config = {'preprocessing':'gridshield_rerun_minmax_v1', 'date_columns':list(map(str,date_cols)), 'feature_names':expected, 'embedding_dim':64, 'scaler_scale':scaler.scale_.tolist(), 'scaler_min':scaler.min_.tolist(), 'train_global_median':float(train_global_median), 'threshold':float(main['Threshold']), 'best_iteration':int(clf_h.best_iteration), 'global_rank':rank, 'global_n':len(te), 'versions':{'python':sys.version.split()[0],'tensorflow':tf.__version__,'xgboost':xgb.__version__,'numpy':np.__version__,'pandas':pd.__version__}}
model.save(export_dir/'bilstm_best.keras')
clf_h.save_model(export_dir/'xgb_hybrid.json')
(export_dir/'inference_config.json').write_text(json.dumps(config,indent=2,allow_nan=False))
# Validate one raw consumer through the same preprocessing and scaler before deployment.
# No customer records are exported in the bundle.
shutil.make_archive(str(export_dir),'zip',root_dir=export_dir)
print('Download this archive from Google Drive:', str(export_dir)+'.zip')
print('Model bundle contains models, scaler metadata, threshold and aggregate explanations only.')
