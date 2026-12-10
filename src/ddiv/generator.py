"""Deterministic query generator.

Each template is written in PostgreSQL and instantiated over the columns and literals of
matching types. Three shapes:
  rowwise  SELECT id, <expr> FROM t ORDER BY id      (one result per test row)
  table    whole-table queries: aggregates, grouping, ordering, set operations, windows
  literal  constant expressions, mainly the error cases (division by zero, overflow, bad casts)
The generator has no randomness: the same version always produces the same queries.
"""
import itertools
import json
import sys

from . import schema as S

INTS, NUMS, FLOATS, BIGS = S.INT_COLS, S.NUM_COLS, S.FLOAT_COLS, S.BIG_COLS
NUMERIC_ALL = INTS + NUMS + FLOATS + BIGS
STRS, DATES, TSS, BOOLS = S.STR_COLS, S.DATE_COLS, S.TS_COLS, S.BOOL_COLS

INT_LITS = ["0", "1", "-1", "2", "3"]
NUM_LITS = ["0.5", "1.5", "-2.5", "2.675"]
STR_LITS = ["'abc'", "'ABC'", "''", "' x '"]
TRUNC_UNITS = ["day", "week", "month", "quarter", "year", "decade", "century", "millennium"]
FIELDS_DATE = ["year", "month", "day", "dow", "isodow", "doy", "week", "quarter", "isoyear", "epoch",
               "decade", "century"]
FIELDS_TS = ["hour", "minute", "second", "milliseconds", "epoch"]
INTERVALS = ["1 day", "1 month", "-1 month", "1 year", "1 week", "1 month 1 day", "1 hour", "13 months"]

# (family, feature, expression template, slot types). Slots: a/c numeric, I int, N numeric,
# F float, B bigint, S/S2 string, D date, T timestamp, O bool, k int literal, x numeric literal,
# L string literal, U trunc unit, E date field, G ts field, V interval
ROWWISE = [
    ("arithmetic", "int_div", "{I} / {J}", "IJ"),
    ("arithmetic", "int_mod", "{I} % {J}", "IJ"),
    ("arithmetic", "int_div_lit", "{I} / {k}", "Ik"),
    ("arithmetic", "neg_div", "-{I} / {J}", "IJ"),
    ("arithmetic", "mixed_div", "{I} * 1.0 / {J}", "IJ"),
    ("arithmetic", "num_div", "{N} / 3", "N"),
    ("arithmetic", "float_div", "{F} / 3", "F"),
    ("arithmetic", "big_plus_float", "{B} + 0.0", "B"),
    ("arithmetic", "big_times_float", "{B} * 1.0", "B"),
    ("arithmetic", "caret", "{I} ^ 2", "I"),
    ("arithmetic", "power", "power({a}, 2)", "a"),
    ("arithmetic", "abs", "abs({a})", "a"),
    ("arithmetic", "num_mul", "{N} * {N}", "N"),
    ("arithmetic", "num_plus_lit", "{N} + {x}", "Nx"),
    ("arithmetic", "mod_fn", "mod({I}, {J})", "IJ"),
    ("arithmetic", "div_fn", "div({I}, {J})", "IJ"),
    ("rounding", "round", "round({a})", "a"),
    ("rounding", "round_1", "round({N}, 1)", "N"),
    ("rounding", "round_2", "round({N}, 2)", "N"),
    ("rounding", "round_neg", "round({N}, -1)", "N"),
    ("rounding", "trunc", "trunc({a})", "a"),
    ("rounding", "trunc_1", "trunc({N}, 1)", "N"),
    ("rounding", "ceil", "ceil({a})", "a"),
    ("rounding", "floor", "floor({a})", "a"),
    ("rounding", "sign", "sign({a})", "a"),
    ("cast", "num_to_int", "CAST({N} AS INTEGER)", "N"),
    ("cast", "float_to_int", "CAST({F} AS INTEGER)", "F"),
    ("cast", "num_to_bigint", "CAST({N} AS BIGINT)", "N"),
    ("cast", "float_to_numeric", "CAST({F} AS NUMERIC(10,2))", "F"),
    ("cast", "int_to_numeric", "CAST({I} AS NUMERIC(10,2))", "I"),
    ("cast", "int_to_text", "CAST({I} AS TEXT)", "I"),
    ("cast", "num_to_text", "CAST({N} AS TEXT)", "N"),
    ("cast", "float_to_text", "CAST({F} AS TEXT)", "F"),
    ("cast", "date_to_text", "CAST({D} AS TEXT)", "D"),
    ("cast", "ts_to_text", "CAST({T} AS TEXT)", "T"),
    ("cast", "bool_to_text", "CAST({O} AS TEXT)", "O"),
    ("cast", "bool_to_int", "CAST({O} AS INTEGER)", "O"),
    ("cast", "int_to_bool", "CAST({I} AS BOOLEAN)", "I"),
    ("cast", "ts_to_date", "CAST({T} AS DATE)", "T"),
    ("cast", "pg_cast_op", "{N}::INTEGER", "N"),
    ("string", "concat_op", "{S} || {S2}", "SS"),
    ("string", "concat_op_int", "{S} || {I}", "SI"),
    ("string", "concat_fn", "concat({S}, {S2})", "SS"),
    ("string", "concat_null", "{S} || NULL", "S"),
    ("string", "upper", "upper({S})", "S"),
    ("string", "lower", "lower({S})", "S"),
    ("string", "length", "length({S})", "S"),
    ("string", "octet_length", "octet_length({S})", "S"),
    ("string", "substring", "substring({S}, {k}, 2)", "Sk"),
    ("string", "substring_from", "substring({S} FROM 2)", "S"),
    ("string", "left", "left({S}, {k})", "Sk"),
    ("string", "right", "right({S}, {k})", "Sk"),
    ("string", "position", "position({S2} IN {S})", "SS"),
    ("string", "strpos", "strpos({S}, {S2})", "SS"),
    ("string", "trim", "trim({S})", "S"),
    ("string", "ltrim", "ltrim({S})", "S"),
    ("string", "rtrim", "rtrim({S})", "S"),
    ("string", "replace", "replace({S}, 'b', 'X')", "S"),
    ("string", "reverse", "reverse({S})", "S"),
    ("string", "lpad", "lpad({S}, 4, '*')", "S"),
    ("string", "rpad", "rpad({S}, 4, '*')", "S"),
    ("string", "repeat", "repeat({S}, 2)", "S"),
    ("string", "initcap", "initcap({S})", "S"),
    ("string", "split_part", "split_part({S}, 'b', 1)", "S"),
    ("string", "regexp_replace", "regexp_replace({S}, '[a-c]', 'X')", "S"),
    ("string", "ascii", "ascii({S})", "S"),
    ("string", "like", "{S} LIKE 'a%'", "S"),
    ("string", "like_upper", "{S} LIKE 'A%'", "S"),
    ("string", "ilike", "{S} ILIKE 'a%'", "S"),
    ("string", "like_escape", "{S} LIKE '%\\%%'", "S"),
    ("string", "eq_lit", "{S} = {L}", "SL"),
    ("string", "lt_lit", "{S} < 'b'", "S"),
    ("string", "lt_col", "{S} < {S2}", "SS"),
    ("null", "greatest", "GREATEST({I}, {J})", "IJ"),
    ("null", "least", "LEAST({I}, {J})", "IJ"),
    ("null", "greatest_text", "GREATEST({S}, {S2})", "SS"),
    ("null", "coalesce", "COALESCE({I}, {k})", "Ik"),
    ("null", "nullif", "NULLIF({I}, {k})", "Ik"),
    ("null", "distinct_from", "{I} IS DISTINCT FROM {J}", "IJ"),
    ("null", "eq_null", "{I} = NULL", "I"),
    ("null", "case_no_else", "CASE WHEN {I} > 0 THEN 'pos' END", "I"),
    ("null", "not_gt", "NOT ({I} > 0)", "I"),
    ("boolean", "and_null", "{O} AND NULL", "O"),
    ("boolean", "or_null", "{O} OR NULL", "O"),
    ("boolean", "not", "NOT {O}", "O"),
    ("boolean", "eq_true", "{O} = TRUE", "O"),
    ("temporal", "date_plus_interval", "{D} + INTERVAL '{V}'", "DV"),
    ("temporal", "ts_plus_interval", "{T} + INTERVAL '{V}'", "TV"),
    ("temporal", "date_plus_int", "{D} + {k}", "Dk"),
    ("temporal", "date_minus_date", "{D} - DATE '2000-01-01'", "D"),
    ("temporal", "ts_minus_ts_epoch", "EXTRACT(epoch FROM {T} - TIMESTAMP '2000-01-01 00:00:00')", "T"),
    ("temporal", "date_trunc_date", "date_trunc('{U}', {D})", "DU"),
    ("temporal", "date_trunc_ts", "date_trunc('{U}', {T})", "TU"),
    ("temporal", "extract_date", "EXTRACT({E} FROM {D})", "DE"),
    ("temporal", "extract_ts", "EXTRACT({G} FROM {T})", "TG"),
    ("temporal", "date_part", "date_part('{E}', {D})", "DE"),
    ("temporal", "to_char", "to_char({D}, 'YYYY-MM-DD')", "D"),
    ("temporal", "to_char_dy", "to_char({D}, 'Dy DD Mon YYYY')", "D"),
    ("temporal", "make_date", "make_date(2024, 2, {k})", "k"),
    ("temporal", "date_lt_ts", "{D} < {T}", "DT"),
    ("temporal", "last_day_trick", "CAST(date_trunc('month', {D}) + INTERVAL '1 month' - INTERVAL '1 day' AS DATE)", "D"),
]

TABLE = [  # (family, feature, sql template, slot types, ordered)
    ("aggregate", "avg", "SELECT avg({a}) FROM t", "a", True),
    ("aggregate", "sum", "SELECT sum({a}) FROM t", "a", True),
    ("aggregate", "count_col", "SELECT count({a}) FROM t", "a", True),
    ("aggregate", "count_distinct", "SELECT count(DISTINCT {S}) FROM t", "S", True),
    ("aggregate", "min_text", "SELECT min({S}) FROM t", "S", True),
    ("aggregate", "max_text", "SELECT max({S}) FROM t", "S", True),
    ("aggregate", "stddev", "SELECT stddev({a}) FROM t", "a", True),
    ("aggregate", "variance", "SELECT variance({a}) FROM t", "a", True),
    ("aggregate", "stddev_pop", "SELECT stddev_pop({a}) FROM t", "a", True),
    ("aggregate", "sum_div_count", "SELECT sum({I}) / count({I}) FROM t", "I", True),
    ("aggregate", "avg_distinct", "SELECT avg(DISTINCT {I}) FROM t", "I", True),
    ("aggregate", "bool_and", "SELECT bool_and({O}) FROM t", "O", True),
    ("aggregate", "bool_or", "SELECT bool_or({O}) FROM t", "O", True),
    ("aggregate", "string_agg", "SELECT string_agg({S}, ',' ORDER BY id) FROM t", "S", True),
    ("aggregate", "empty_sum", "SELECT sum({a}) FROM t WHERE id < 0", "a", True),
    ("aggregate", "empty_count", "SELECT count({a}) FROM t WHERE id < 0", "a", True),
    ("aggregate", "empty_avg", "SELECT avg({a}) FROM t WHERE id < 0", "a", True),
    ("aggregate", "empty_string_agg", "SELECT string_agg({S}, ',') FROM t WHERE id < 0", "S", True),
    ("aggregate", "filter_clause", "SELECT count(*) FILTER (WHERE {I} > 0) FROM t", "I", True),
    ("grouping", "group_count", "SELECT {S}, count(*) FROM t GROUP BY {S} ORDER BY {S}", "S", True),
    ("grouping", "group_null", "SELECT {I} > 0 AS k, count(*) FROM t GROUP BY 1 ORDER BY 1", "I", True),
    ("grouping", "having", "SELECT {O}, sum({I}) FROM t GROUP BY {O} HAVING sum({I}) > 0 ORDER BY {O}", "OI", True),
    ("grouping", "group_date_trunc", "SELECT date_trunc('{U}', {D}) AS k, count(*) FROM t GROUP BY 1 ORDER BY 1", "DU", True),
    ("ordering", "order_asc", "SELECT id FROM t ORDER BY {c}, id", "c", True),
    ("ordering", "order_desc", "SELECT id FROM t ORDER BY {c} DESC, id", "c", True),
    ("ordering", "order_limit", "SELECT id FROM t ORDER BY {c}, id LIMIT 3", "c", True),
    ("ordering", "order_offset", "SELECT id FROM t ORDER BY {c}, id LIMIT 3 OFFSET 2", "c", True),
    ("ordering", "order_nulls_first", "SELECT id FROM t ORDER BY {c} NULLS FIRST, id", "c", True),
    ("ordering", "order_expr", "SELECT id FROM t ORDER BY lower({S}), id", "S", True),
    ("setop", "union", "SELECT {c} AS v FROM t UNION SELECT {c} FROM t ORDER BY 1", "c", True),
    ("setop", "union_all_count", "SELECT count(*) FROM (SELECT {c} FROM t UNION ALL SELECT {c} FROM t) AS u", "c", True),
    ("setop", "intersect", "SELECT {c} AS v FROM t INTERSECT SELECT {c} FROM t WHERE id > 3 ORDER BY 1", "c", True),
    ("setop", "except", "SELECT {c} AS v FROM t EXCEPT SELECT {c} FROM t WHERE id > 3 ORDER BY 1", "c", True),
    ("setop", "distinct", "SELECT DISTINCT {c} AS v FROM t ORDER BY 1", "c", True),
    ("setop", "in_null", "SELECT id FROM t WHERE {I} NOT IN (SELECT {J} FROM t) ORDER BY id", "IJ", True),
    ("window", "row_number", "SELECT id, row_number() OVER (ORDER BY {c}, id) FROM t ORDER BY id", "c", True),
    ("window", "rank", "SELECT id, rank() OVER (ORDER BY {c}) FROM t ORDER BY id", "c", True),
    ("window", "dense_rank", "SELECT id, dense_rank() OVER (ORDER BY {c}) FROM t ORDER BY id", "c", True),
    ("window", "running_sum", "SELECT id, sum({I}) OVER (ORDER BY id) FROM t ORDER BY id", "I", True),
    ("window", "running_avg", "SELECT id, avg({I}) OVER (ORDER BY id) FROM t ORDER BY id", "I", True),
    ("window", "lag", "SELECT id, lag({I}) OVER (ORDER BY id) FROM t ORDER BY id", "I", True),
    ("window", "lead_default", "SELECT id, lead({I}, 1, -99) OVER (ORDER BY id) FROM t ORDER BY id", "I", True),
    ("window", "first_value", "SELECT id, first_value({I}) OVER (ORDER BY {c}, id) FROM t ORDER BY id", "Ic", True),
    ("window", "default_frame_peers", "SELECT id, sum({I}) OVER (ORDER BY {O}) FROM t ORDER BY id", "IO", True),
    ("window", "last_value_default_frame", "SELECT id, last_value({I}) OVER (ORDER BY {c}, id) FROM t ORDER BY id", "Ic", True),
    ("window", "ntile", "SELECT id, ntile(4) OVER (ORDER BY id) FROM t ORDER BY id", "", True),
    ("window", "percent_rank", "SELECT id, percent_rank() OVER (ORDER BY {c}) FROM t ORDER BY id", "c", True),
    ("window", "cume_dist", "SELECT id, cume_dist() OVER (ORDER BY {c}) FROM t ORDER BY id", "c", True),
    ("window", "partition_avg", "SELECT id, avg({I}) OVER (PARTITION BY {O}) FROM t ORDER BY id", "IO", True),
]

LITERAL = [  # (family, feature, expression)
    ("error", "int_div_zero", "1 / 0"),
    ("error", "num_div_zero", "1.0 / 0"),
    ("error", "mod_zero", "5 % 0"),
    ("error", "float_div_zero", "CAST(1 AS DOUBLE PRECISION) / 0"),
    ("error", "int_overflow_add", "CAST(2147483647 AS INTEGER) + 1"),
    ("error", "int_overflow_mul", "CAST(65536 AS INTEGER) * 65536"),
    ("error", "bigint_overflow", "CAST(9223372036854775807 AS BIGINT) + 1"),
    ("error", "cast_bad_int", "CAST('abc' AS INTEGER)"),
    ("error", "cast_bad_date", "CAST('2024-02-30' AS DATE)"),
    ("error", "cast_out_of_range_int", "CAST(3000000000 AS INTEGER)"),
    ("error", "sqrt_neg", "sqrt(-1)"),
    ("error", "ln_zero", "ln(0)"),
    ("error", "log_neg", "log(-10)"),
    ("error", "power_zero_neg", "power(0, -1)"),
    ("error", "substring_neg_len", "substring('abc', 1, -1)"),
    ("error", "repeat_neg", "repeat('ab', -1)"),
    ("error", "make_date_bad", "make_date(2023, 2, 29)"),
    ("error", "int_from_text_space", "CAST(' 42 ' AS INTEGER)"),
    ("literal", "int_div", "7 / 2"),
    ("literal", "neg_int_div", "-7 / 2"),
    ("literal", "neg_mod", "-7 % 2"),
    ("literal", "exact_decimal", "0.1 + 0.2 = 0.3"),
    ("literal", "round_half_num", "round(2.5)"),
    ("literal", "round_half_neg", "round(-2.5)"),
    ("literal", "round_2675", "round(2.675, 2)"),
    ("literal", "round_half_float", "round(CAST(2.5 AS DOUBLE PRECISION))"),
    ("literal", "cast_round", "CAST(2.5 AS INTEGER)"),
    ("literal", "cast_round_neg", "CAST(-2.5 AS INTEGER)"),
    ("literal", "text_to_bool", "CAST('yes' AS BOOLEAN)"),
    ("literal", "float_text", "CAST(0.1 AS DOUBLE PRECISION) * 3"),
    ("literal", "big_float", "CAST(1e20 AS DOUBLE PRECISION)"),
    ("literal", "numeric_scale", "CAST(1 AS NUMERIC(10,3))"),
    ("literal", "int_text_concat", "'v' || 1.50"),
    ("literal", "century_2000", "EXTRACT(century FROM DATE '2000-12-31')"),
    ("literal", "century_2001", "EXTRACT(century FROM DATE '2001-01-01')"),
    ("literal", "week_jan1", "EXTRACT(week FROM DATE '2021-01-01')"),
    ("literal", "dow_sunday", "EXTRACT(dow FROM DATE '2024-01-07')"),
    ("literal", "month_end_add", "DATE '2024-01-31' + INTERVAL '1 month'"),
    ("literal", "array_index", "(ARRAY[10, 20, 30])[1]"),
    ("literal", "array_index_zero", "(ARRAY[10, 20, 30])[0]"),
    ("literal", "array_index_neg", "(ARRAY[10, 20, 30])[-1]"),
    ("literal", "array_length", "array_length(ARRAY[1, 2, 3], 1)"),
    ("literal", "string_length_unicode", "length('héllo')"),
    ("literal", "upper_unicode", "upper('straße')"),
    ("literal", "like_case", "'abc' LIKE 'ABC'"),
    ("literal", "trailing_space_eq", "'abc' = 'abc '"),
    ("literal", "empty_vs_null", "'' IS NULL"),
    ("literal", "concat_ws_null", "concat_ws(',', 'a', NULL, 'b')"),
    ("literal", "nullif_empty", "NULLIF('', '') IS NULL"),
    ("literal", "greatest_null", "GREATEST(1, NULL, 3)"),
    ("literal", "least_null", "LEAST(1, NULL, 3)"),
    ("literal", "bool_int_compare", "TRUE = (1 = 1)"),
    ("literal", "between_symmetric", "5 BETWEEN SYMMETRIC 10 AND 1"),
]

SLOT = {
    "I": INTS, "J": ["j"], "N": NUMS, "F": FLOATS, "B": BIGS, "a": NUMERIC_ALL,
    "S": STRS, "D": DATES, "T": TSS, "O": BOOLS,
    "k": INT_LITS, "x": NUM_LITS, "L": STR_LITS, "U": TRUNC_UNITS, "E": FIELDS_DATE,
    "G": FIELDS_TS, "V": INTERVALS,
    "c": ["i", "n", "f", "s", "d", "bo"],
}
# A template's slot letter maps to its placeholder name; S twice means {S} and {S2}.
NAMES = {"I": "I", "J": "J", "N": "N", "F": "F", "B": "B", "a": "a", "S": "S", "D": "D", "T": "T", "O": "O",
         "k": "k", "x": "x", "L": "L", "U": "U", "E": "E", "G": "G", "V": "V", "c": "c"}


def _bindings(slots):
    names, pools = [], []
    seen = set()
    for ch in slots:
        name = NAMES[ch]
        if name in seen and ch == "S":
            name = "S2"
        elif name in seen:
            continue
        seen.add(name)
        names.append(name)
        pools.append(SLOT[ch])
    for combo in itertools.product(*pools):
        yield dict(zip(names, combo))


def generate():
    out = []

    def add(shape, family, feature, sql, ordered, binding):
        out.append({"qid": f"Q{len(out) + 1:05d}", "shape": shape, "family": family, "feature": feature,
                    "sql_pg": sql, "ordered": ordered, "binding": binding})

    for family, feature, expr, slots in ROWWISE:
        for b in _bindings(slots):
            add("rowwise", family, feature, f"SELECT id, {expr.format(**b)} AS v FROM t ORDER BY id", True, b)
    for family, feature, sql, slots, ordered in TABLE:
        for b in _bindings(slots):
            add("table", family, feature, sql.format(**b), ordered, b)
    for family, feature, expr in LITERAL:
        add("literal", family, feature, f"SELECT {expr} AS v", True, {})
    return out


if __name__ == "__main__":
    qs = generate()
    with open(sys.argv[1], "w", encoding="utf-8") as fh:
        for q in qs:
            fh.write(json.dumps(q, ensure_ascii=False) + "\n")
    from collections import Counter
    print(len(qs), "queries", dict(Counter(q["family"] for q in qs)))
