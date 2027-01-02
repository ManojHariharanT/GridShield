# SGCC data contract

The supplied research record describes 42,372 consumers, with 27,117 training, 6,780 validation and 8,475 held-out cases. The span from 1 January 2014 to 31 October 2016 contains 1,035 calendar days. **18 September 2016 has no column**. Each model row therefore contains 1,034 values.

## Files

|Field|Use|
|---|---|
|CONS_NO|Unique nonempty consumer reference. The UI displays the supplied text without inventing identity or address.|
|FLAG|Binary label for research only. A one denotes the theft-labelled class. Inference drops this column.|
|Daily values|One header per configured date using the original YYYY/M/D spelling, such as 2014/1/1. Reordering is accepted when the header set is exact.|

Download the actual template using the Consumer Analysis page or GET /api/template. A blank field, NA, NaN, null or a JSON null is missing. Zero is an observation. Do not insert the absent calendar date. Do not add an index column. Field names are case sensitive. Analysis needs at least one observed value. Use finite readings within the numeric bound. Consumer references may be up to 120 printable characters and must avoid spreadsheet formula prefixes.

For retraining, supply an authorised CSV containing the exact headers plus both CONS_NO and FLAG. Preserve the original row order to reproduce the seeded split. The research loader rejects duplicates, absent labels, infinities and wholly unobserved rows. Review exclusions before any change to the cohort.

No full SGCC file was supplied in this checkout. Ten labelled examples and two synthetic input files support demonstration and verification only. The UI uses raw values without assuming a physical unit. Never map these identifiers to people. Distribution permission for the inherited files has not been established.
