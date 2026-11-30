import io

import pytest

import simdjson


INVALID_UTF8 = [
    b'["\xff"]',
    b'["\xe2\x82"]',
    b'["ok", "\xc3\xa9\xe4\xb8\xad\xff"]',
    b'["\xed\xa0\x80"]',
    b'["\xf4\x90\x80\x80"]',
]


@pytest.fixture(params=[name for name, _ in simdjson.Parser().get_implementations()])
def utf8_parser(request):
    settings = simdjson.Parser()
    original = settings.implementation[0]
    try:
        settings.implementation = request.param
        yield simdjson.Parser()
    finally:
        settings.implementation = original


def expected_utf8_error(data):
    with pytest.raises(UnicodeDecodeError) as error:
        data.decode('utf-8')
    return error.value


def assert_utf8_error(actual, expected):
    assert actual.encoding == expected.encoding
    assert actual.object == expected.object
    assert actual.start == expected.start
    assert actual.end == expected.end
    assert actual.reason == expected.reason
    assert str(actual) == str(expected)


@pytest.mark.parametrize('data', INVALID_UTF8)
@pytest.mark.parametrize('source_type', [bytes, bytearray, memoryview])
@pytest.mark.parametrize('recursive', [False, True])
def test_parse_utf8_error_context(utf8_parser, data, source_type, recursive):
    with pytest.raises(UnicodeDecodeError) as error:
        utf8_parser.parse(source_type(data), recursive=recursive)
    assert_utf8_error(error.value, expected_utf8_error(data))
    assert utf8_parser.parse(b'[1]', recursive=True) == [1]


@pytest.mark.parametrize('data', INVALID_UTF8)
@pytest.mark.parametrize('recursive', [False, True])
def test_load_utf8_error_context(utf8_parser, data, recursive, tmp_path):
    path = tmp_path / 'invalid.json'
    path.write_bytes(data)
    with pytest.raises(UnicodeDecodeError) as error:
        utf8_parser.load(path, recursive=recursive)
    path.unlink()
    assert_utf8_error(error.value, expected_utf8_error(data))
    assert utf8_parser.parse(b'[1]', recursive=True) == [1]


@pytest.mark.parametrize('data', INVALID_UTF8)
@pytest.mark.parametrize('from_file', [False, True])
def test_dropin_utf8_error_context(utf8_parser, data, from_file):
    with pytest.raises(UnicodeDecodeError) as error:
        if from_file:
            simdjson.load(io.BytesIO(data))
        else:
            simdjson.loads(data)
    assert_utf8_error(error.value, expected_utf8_error(data))


def test_utf8_error_input_snapshot(utf8_parser):
    source = bytearray(b'["\xff"]')
    with pytest.raises(UnicodeDecodeError) as error:
        utf8_parser.parse(source)
    source[:] = b'["x"]'
    assert_utf8_error(error.value, expected_utf8_error(b'["\xff"]'))


def test_unclosed_string_error_precedes_utf8_error(utf8_parser):
    with pytest.raises(ValueError, match='UNCLOSED_STRING') as error:
        utf8_parser.parse(b'["\xe2\x82')
    assert not isinstance(error.value, UnicodeDecodeError)


@pytest.mark.parametrize('data', [b'\xe2\x82', b'\xf0\x9f'])
def test_truncated_utf8_without_json_structure(utf8_parser, data):
    # The fallback may report invalid JSON structure before invalid encoding.
    with pytest.raises(ValueError) as error:
        utf8_parser.parse(data)
    if isinstance(error.value, UnicodeDecodeError):
        assert_utf8_error(error.value, expected_utf8_error(data))
    else:
        assert str(error.value).startswith('TAPE_ERROR:')
