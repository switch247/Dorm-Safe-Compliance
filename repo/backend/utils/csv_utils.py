"""CSV import/export utilities."""
import csv
import io


def parse_csv(file_content, expected_headers=None):
    """Parse CSV content and return (headers, rows, errors).

    Returns:
        headers: list of column headers
        rows: list of dicts
        errors: list of {row, field, message} dicts
    """
    errors = []
    try:
        text = file_content.decode('utf-8-sig') if isinstance(file_content, bytes) else file_content
        reader = csv.DictReader(io.StringIO(text))
        headers = reader.fieldnames or []

        if expected_headers:
            missing = set(expected_headers) - set(headers)
            if missing:
                return headers, [], [{'row': 0, 'field': None,
                                       'message': f'Missing required columns: {", ".join(missing)}'}]

        rows = []
        for i, row in enumerate(reader, start=2):
            rows.append(row)
        return headers, rows, errors

    except Exception as e:
        return [], [], [{'row': 0, 'field': None, 'message': f'CSV parse error: {str(e)}'}]


def generate_csv(headers, rows):
    """Generate CSV string from headers and list of dicts."""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=headers, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return output.getvalue()
