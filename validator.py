"""ISDOC XML validation against XSD schema and Schematron rules."""

import re
from pathlib import Path
from lxml import etree

XSD_PATH = Path(__file__).parent / "schema" / "isdoc-invoice-6.0.2.xsd"
SCH_PATH = Path(__file__).parent / "schema" / "isdoc-6.0.2.sch"

_xsd_schema = None


def _get_xsd_schema() -> etree.XMLSchema:
    global _xsd_schema
    if _xsd_schema is None:
        xsd_doc = etree.parse(str(XSD_PATH))
        _xsd_schema = etree.XMLSchema(xsd_doc)
    return _xsd_schema


def clean_xml_response(text: str) -> str:
    """Strip markdown fences and leading/trailing whitespace from LLM response."""
    text = text.strip()
    # Remove ```xml ... ``` wrapping
    text = re.sub(r'^```(?:xml)?\s*\n', '', text)
    text = re.sub(r'\n```\s*$', '', text)
    text = text.strip()
    return text


def validate_xsd(xml_string: str) -> list[str]:
    """Validate XML against ISDOC XSD. Returns list of error messages."""
    errors = []
    try:
        doc = etree.fromstring(xml_string.encode("utf-8"))
        schema = _get_xsd_schema()
        if not schema.validate(doc):
            for err in schema.error_log:
                errors.append(f"XSD Line {err.line}: {err.message}")
    except etree.XMLSyntaxError as e:
        errors.append(f"XML Syntax Error: {e}")
    return errors


def validate_schematron(xml_string: str) -> list[str]:
    """Validate XML against ISDOC Schematron rules using manual XPath evaluation."""
    errors = []
    try:
        doc = etree.fromstring(xml_string.encode("utf-8"))
        sch_doc = etree.parse(str(SCH_PATH))
        ns = {"sch": "http://purl.oclc.org/dsdl/schematron"}
        isdoc_ns = {"isdoc": "http://isdoc.cz/namespace/2013"}

        for rule in sch_doc.xpath("//sch:rule", namespaces=ns):
            context_expr = rule.get("context")
            if not context_expr:
                continue
            try:
                context_nodes = doc.xpath(context_expr, namespaces=isdoc_ns)
            except Exception:
                continue

            for assert_el in rule.xpath("sch:assert", namespaces=ns):
                test_expr = assert_el.get("test")
                message = (assert_el.text or "").strip()
                if not test_expr:
                    continue

                # Adapt XSLT2-only constructs to XPath 1.0
                test_expr_adapted = test_expr
                # "every $x in EXPR satisfies COND" -> skip (can't express in XPath 1.0 reliably)
                if "every " in test_expr_adapted or "satisfies " in test_expr_adapted:
                    continue
                # Sequence match like "(2,3,6)" -> translate to "= 2 or = 3 or = 6" style
                # e.g. "isdoc:DocumentType = (2,3,6)" is XSLT2; skip complex ones
                if "(" in test_expr_adapted and "," in test_expr_adapted:
                    # Try to handle "EXPR = (val1,val2,...)" pattern
                    import re as _re
                    m = _re.match(r'^(.+?)\s*=\s*\(([^)]+)\)\s*$', test_expr_adapted)
                    if m:
                        lhs = m.group(1)
                        vals = [v.strip() for v in m.group(2).split(",")]
                        parts = [f"{lhs} = {v}" for v in vals]
                        test_expr_adapted = " or ".join(parts)
                    else:
                        continue

                for node in context_nodes:
                    try:
                        result = node.xpath(test_expr_adapted, namespaces=isdoc_ns)
                        # XPath can return bool, list, number, string
                        if isinstance(result, bool):
                            passed = result
                        elif isinstance(result, list):
                            passed = len(result) > 0
                        else:
                            passed = bool(result)
                        if not passed:
                            short_msg = message[:200] if message else test_expr
                            errors.append(f"Schematron: {short_msg}")
                    except Exception:
                        continue
    except Exception as e:
        errors.append(f"Schematron validation error: {e}")
    return errors


def validate_isdoc(xml_string: str) -> list[str]:
    """Run all validations. Returns list of error strings (empty = valid)."""
    xml_string = clean_xml_response(xml_string)
    errors = validate_xsd(xml_string)
    if not errors:
        # Only run schematron if XSD passes (otherwise doc may not parse)
        errors.extend(validate_schematron(xml_string))
    return errors

