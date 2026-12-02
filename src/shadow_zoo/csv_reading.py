"""Conservative, explicit CSV parsing options; no row dropping or imputation."""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation

import pandas as pd

from .input_contracts import InputContractError


def read_options(value: dict | None, columns: tuple[str, ...]) -> dict:
    value = {} if value is None else value
    allowed = {"sep", "encoding", "dtype", "keep_default_na", "na_values"}
    if not isinstance(value, dict) or set(value) - allowed:
        raise InputContractError("csv", "reader", "unsupported read_options")
    result = {"sep": ",", "encoding": "utf-8", "keep_default_na": True, **value}
    if (
        not isinstance(result["sep"], str)
        or len(result["sep"]) != 1
        or not isinstance(result["encoding"], str)
        or not result["encoding"]
        or type(result["keep_default_na"]) is not bool
    ):
        raise InputContractError("csv", "reader", "invalid separator/encoding/NA policy")
    dtypes = result.get("dtype", {})
    if (
        not isinstance(dtypes, dict)
        or set(dtypes) - set(columns)
        or any(
            not isinstance(v, str) or v not in {"str", "string", "int64", "float64", "category"}
            for v in dtypes.values()
        )
    ):
        raise InputContractError("csv", "reader", "unsupported column dtype declaration")
    nas = result.get("na_values", [])
    if not isinstance(nas, list) or any(not isinstance(v, str) for v in nas):
        raise InputContractError("csv", "reader", "na_values must be explicit string tokens")
    result["on_bad_lines"] = "error"
    result["skip_blank_lines"] = False
    return result


def read_csv(content: bytes, options: dict, *, role: str) -> pd.DataFrame:
    try:
        _raw_preflight(content, options, role=role, method="csv")
        return pd.read_csv(io.BytesIO(content), **options)
    except InputContractError:
        raise
    except (ValueError, UnicodeError, LookupError, csv.Error) as error:
        raise InputContractError(
            "csv",
            role,
            "CSV parsing failed under declared read_options",
            error_type=type(error).__name__,
            declared_dtypes=options.get("dtype", {}),
        ) from error


def _raw_preflight(
    content: bytes,
    options: dict,
    *,
    role: str,
    method: str,
    expected_columns: tuple[str, ...] | None = None,
) -> tuple[list, list]:
    """One lexical scanner for legacy width checks and strict-v2 raw headers.

    NONNUMERIC has MINIMAL's quote boundaries. Raw checking preserves strings
    instead of the csv module's additional float conversion; pandas receives
    the original quoting setting. V2 strips an initial encoding BOM as pandas
    does before interpreting its first header field. Legacy scanning is kept.
    """
    strict_v2 = expected_columns is not None
    text = content.decode(options.get("encoding", "utf-8"))
    if strict_v2 and text.startswith("\ufeff"):
        text = text[1:]
    dialect = {"delimiter": options.get("sep", ","), "strict": True}
    if strict_v2:
        mode = options.get("quoting", csv.QUOTE_MINIMAL)
        dialect.update(
            quotechar=options.get("quotechar", '"'),
            quoting=csv.QUOTE_MINIMAL if mode == csv.QUOTE_NONNUMERIC else mode,
            doublequote=options.get("doublequote", True),
            escapechar=options.get("escapechar"),
            skipinitialspace=options.get("skipinitialspace", False),
        )
    reader = csv.reader(io.StringIO(text, newline=""), **dialect)
    header = next(reader, None)
    if not header:
        raise InputContractError(method, role, "CSV requires a nonempty header")
    if strict_v2:
        if any("\x00" in name for name in header):
            raise InputContractError(method, role, "CSV decoded header contains NUL")
        if any(not name.strip() for name in header):
            raise InputContractError(method, role, "CSV raw header contains an empty name")
        if len(set(header)) != len(header):
            raise InputContractError(method, role, "CSV raw header contains duplicate names")
        if len(header) != len(expected_columns) or set(header) != set(expected_columns):
            raise InputContractError(
                method,
                role,
                "CSV raw header differs from declared columns",
                columns=header,
                expected_columns=list(expected_columns),
            )
    records = []
    for record in reader:
        if len(record) != len(header):
            raise InputContractError(
                method,
                role,
                "CSV record width differs from header",
                line=reader.line_num,
                fields=len(record),
                expected_fields=len(header),
            )
        if strict_v2:
            if any("\x00" in field for field in record):
                raise InputContractError(
                    method, role, "CSV decoded field contains NUL", line=reader.line_num
                )
            records.append(record)
    return header, records


def read_options_v2(
    value: dict | None,
    columns: tuple[str, ...],
    *,
    dtypes: dict,
    keep_default_na: bool,
    na_values: dict,
    role: str,
) -> dict:
    """Declare one C-parser dialect; scalar/NA declarations come from the sidecar."""
    value = {} if value is None else value
    allowed = {
        "sep",
        "encoding",
        "quotechar",
        "quoting",
        "doublequote",
        "escapechar",
        "skipinitialspace",
    }
    if type(value) is not dict or set(value) - allowed:
        raise InputContractError("csv_v2", role, "unsupported v2 read_options")
    options = {
        "sep": ",",
        "encoding": "utf-8",
        "quotechar": '"',
        "quoting": csv.QUOTE_MINIMAL,
        "doublequote": True,
        "escapechar": None,
        "skipinitialspace": False,
        **value,
    }
    if (
        type(options["sep"]) is not str
        or len(options["sep"]) != 1
        or options["sep"] in ("\n", "\r", "\x00")
        or type(options["encoding"]) is not str
        or not options["encoding"]
        or type(options["quoting"]) is not int
        or options["quoting"] not in (0, 1, 2, 3)
        or type(options["doublequote"]) is not bool
        or type(options["skipinitialspace"]) is not bool
    ):
        raise InputContractError("csv_v2", role, "invalid v2 separator/encoding/quoting")
    for name in ("quotechar", "escapechar"):
        v = options[name]
        if v is not None and (type(v) is not str or len(v) != 1 or v in ("\n", "\r", "\x00")):
            raise InputContractError(
                "csv_v2", role, "invalid v2 quote/escape character", field=name
            )
    if options["quoting"] != csv.QUOTE_NONE and options["quotechar"] is None:
        raise InputContractError("csv_v2", role, "quoting requires a quote character")
    if (
        type(dtypes) is not dict
        or set(dtypes) != set(columns)
        or any(d not in ("string", "category", "int64", "float64") for d in dtypes.values())
        or type(keep_default_na) is not bool
        or type(na_values) is not dict
        or set(na_values) != set(columns)
        or any(
            type(v) is not list or any(type(t) is not str for t in v) for v in na_values.values()
        )
    ):
        raise InputContractError("csv_v2", role, "invalid concrete scalar/NA declaration")
    # Category labels are explicitly read as strings first. The semantics layer
    # checks vocabulary before category conversion, preventing silent NA coercion.
    options.update(
        dtype={c: "string" if d == "category" else d for c, d in dtypes.items()},
        keep_default_na=keep_default_na,
        na_values=na_values,
        on_bad_lines="error",
        skip_blank_lines=False,
        engine="c",
    )
    return options


def read_csv_v2(
    content: bytes, options: dict, *, role: str, columns: tuple[str, ...]
) -> pd.DataFrame:
    """Read strict headers and retain declared scalar fidelity before identity.

    Exact integer checks are conditional on the explicit int64 declaration;
    they do not infer source scalar intent from numeric-looking text. Binary64
    columns remain declared pandas binary64 values, not exact raw decimals.
    """
    try:
        header, records = _raw_preflight(
            content, options, role=role, method="csv_v2", expected_columns=columns
        )
        frame = pd.read_csv(io.BytesIO(content), **options)
        if frame.columns.tolist() != header or len(frame) != len(records):
            raise InputContractError("csv_v2", role, "pandas parsed layout differs from raw CSV")
        for column in columns:
            dtype = options["dtype"][column]
            series = frame[column]
            if str(series.dtype) != dtype:
                raise InputContractError(
                    "csv_v2",
                    role,
                    "parsed storage dtype differs from declaration",
                    column=column,
                    dtype=str(series.dtype),
                    declared_dtype=dtype,
                )
            index = header.index(column)
            if dtype == "int64":
                for row, record in enumerate(records):
                    try:
                        exact = Decimal(record[index].strip())
                    except InvalidOperation:
                        raise InputContractError(
                            "csv_v2",
                            role,
                            "invalid declared integer lexeme",
                            column=column,
                            row=row,
                        ) from None
                    if (
                        not exact.is_finite()
                        or exact != exact.to_integral_value()
                        or exact < -(2**63)
                        or exact > 2**63 - 1
                    ):
                        raise InputContractError(
                            "csv_v2",
                            role,
                            "integer lexeme outside declared int64 domain",
                            column=column,
                            row=row,
                        )
                    if int(series.iat[row]) != int(exact):
                        raise InputContractError(
                            "csv_v2",
                            role,
                            "integer parsing lost exact source value",
                            column=column,
                            row=row,
                        )
            elif dtype == "string":
                for row, record in enumerate(records):
                    scalar = series.iat[row]
                    if not pd.isna(scalar) and scalar != record[index]:
                        raise InputContractError(
                            "csv_v2",
                            role,
                            "string parsing changed declared lexeme",
                            column=column,
                            row=row,
                        )
        return frame
    except InputContractError:
        raise
    except (ValueError, UnicodeError, LookupError, csv.Error, OverflowError) as error:
        raise InputContractError(
            "csv_v2",
            role,
            "CSV parsing failed under declared v2 read_options",
            error_type=type(error).__name__,
            declared_dtypes=options.get("dtype", {}),
        ) from error
