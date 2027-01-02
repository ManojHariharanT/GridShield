# Reading preparation and features

## V1

An input row is aligned with the exported date list. The original model caps values at 500, calculates each consumer's first and third quartile and clips to 1.5 interquartile ranges outside them with a nonnegative lower bound. It forward-fills, then backward-fills. Median fallbacks follow the notebook. Completely blank records are rejected at the API. This is retrospective screening using a complete historical window.

|Feature|Meaning|
|---|---|
|mean|Typical daily level after cleaning|
|std|Sample standard deviation across dates|
|min, max|Lowest and highest cleaned readings|
|skewness|Asymmetry of the distribution|
|kurtosis|Tail weight relative to a normal distribution|
|cv|Standard deviation divided by mean plus 0.000001|
|rolling_7d_var_mean|Average variance over seven successive columns, capped at 500|
|peak_offpeak_ratio|Mean of the top tenth divided by the bottom tenth mean plus 0.5, clipped to 0–100|
|zero_days_ratio|Fraction of cleaned readings equal to zero|
|missing_ratio|Fraction absent in the original input|

There are eleven features because the extrema are two separate inputs. The application preview average uses observed raw readings. The model's cleaned average can differ. The daily chart never substitutes zero for a missing value. A weekly bucket covers seven calendar days starting at the first schema date. Monthly and yearly buckets follow the calendar. Moving averages use available observations in the previous seven or thirty calendar days, inclusive.

## Experimental branch

The same Python transform is used in V2 training and the optional hybrid runtime. It measures raw zero streaks, longest and leading gaps, mean time since observation, completeness, variations in calendar week, month and month-of-year means, linear slope, abrupt reductions, lag-one dependence, normalised entropy, recent versus earlier mean, window shifts, median absolute deviation, interquartile range and frequency of large first differences. Gap length and consecutive readings refer to available schema positions.

V2 fixes a nonnegative cap before row-wise clipping. It compares two-sided filling, median and linear interpolation. Mask mode adds missing indicators, normalised gap age and a leading-gap channel. Date-wise scaler parameters come only from training rows. A stride subsamples the sequence, while statistics retain all dates. Test code compares one-record and batch transforms. Changes invalidate exported feature schemas and need a new version.
