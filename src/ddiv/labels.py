"""Root-cause labels for silent divergences, assigned by inspecting the PostgreSQL query, the
translated query and both results. One primary cause per (feature, target).

Categories
  error_handling       PostgreSQL raises an error; the target returns NULL or a value
  numeric_semantics    integer division, decimal precision and exactness, rounding, cast rounding
  text_rendering       a value converted to text is spelled differently
  string_semantics     LIKE case and escape rules, Unicode case mapping, substring bounds
  temporal_semantics   century boundaries, fractional seconds, date/interval types, SQLite text dates
  operator_semantics   an operator or subscript means something else in the target (e.g. ^, [-1])
  translation_defect   the generated SQL evidently performs a different operation than the source
"""

CAUSES = ["error_handling", "numeric_semantics", "text_rendering", "string_semantics",
          "temporal_semantics", "operator_semantics", "translation_defect"]

# feature -> cause, or feature -> {target base or "*": cause}
LABELS = {
    "sum_div_count": "numeric_semantics",
    "int_div": "numeric_semantics",
    "neg_div": "numeric_semantics",
    "neg_int_div": "numeric_semantics",
    "num_div": "numeric_semantics",
    "exact_decimal": "numeric_semantics",
    "round_2675": "numeric_semantics",
    "round_half_float": "numeric_semantics",
    "round": "numeric_semantics",
    "round_neg": "numeric_semantics",
    "float_to_int": "numeric_semantics",
    "num_to_int": "numeric_semantics",
    "num_to_bigint": "numeric_semantics",
    "pg_cast_op": "numeric_semantics",
    "cast_round": "numeric_semantics",
    "cast_round_neg": "numeric_semantics",
    "int_div_lit": "numeric_semantics",
    "bool_to_text": "text_rendering",
    "float_to_text": "text_rendering",
    "num_to_text": "text_rendering",
    "ts_to_text": "text_rendering",
    "int_text_concat": "text_rendering",
    "like": "string_semantics",
    "like_upper": "string_semantics",
    "like_case": "string_semantics",
    "like_escape": "string_semantics",
    "upper": "string_semantics",
    "upper_unicode": "string_semantics",
    "substring": "string_semantics",
    "date_trunc_date": "temporal_semantics",
    "date_trunc_ts": "temporal_semantics",
    "group_date_trunc": "temporal_semantics",
    "extract_ts": "temporal_semantics",
    "date_plus_interval": "temporal_semantics",
    "date_plus_int": "temporal_semantics",
    "date_minus_date": "temporal_semantics",
    "date_lt_ts": "temporal_semantics",
    "to_char": "temporal_semantics",
    "caret": "operator_semantics",
    "array_index_neg": "operator_semantics",
    "trunc_1": "translation_defect",          # sqlite: TRUNC(n) drops the precision argument
    "float_to_numeric": "translation_defect",  # sqlite: CAST(f AS REAL(10, 2)) drops NUMERIC scale
    "int_to_bool": "translation_defect",       # sqlite: BOOLEAN cast emitted as CAST(... AS INTEGER)
    "text_to_bool": "translation_defect",      # sqlite: CAST('yes' AS INTEGER) yields 0
    "ts_plus_interval": "translation_defect",  # sqlite: DATE(ts, ...) drops the time of day
    "to_char_dy": {"datafusion": "temporal_semantics", "*": "translation_defect"},  # 'Dy' -> '%uy'
}


def cause(family, feature, target, outcome=None):
    """A masked error is always error_handling; otherwise the feature label applies."""
    if outcome == "masked_error" or family == "error":
        return "error_handling"
    lab = LABELS.get(feature)
    if lab is None:
        return "unlabelled"
    if isinstance(lab, dict):
        base = target.split("+")[0]
        return lab.get(base, lab["*"])
    return lab
