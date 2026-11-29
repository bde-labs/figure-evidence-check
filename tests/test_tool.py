import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from figure_evidence_check import cli
from figure_evidence_check.checker import tokens


class ToolTests(unittest.TestCase):
    def run_cli(self, pages: object, answers: object) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = cli.main(['pages', 'answers'], pages_data=pages, answers_data=answers)
        return result, out.getvalue(), err.getvalue()

    def assert_verdict(self, page: str, answer: object, verdict: str) -> None:
        code, out, err = self.run_cli({'1': page}, [answer])
        self.assertEqual(code, 0 if verdict == 'pass' else 1)
        self.assertEqual(out.splitlines()[0], '1: ' + verdict)
        self.assertEqual(err, '')

    def answer(self, quote: str, value: object) -> dict[str, object]:
        return {'value': value, 'scale': 'millions', 'page': 1, 'quote': quote,
                'units_quote': 'in millions', 'column_quote': None}

    def test_synthetic_cases(self) -> None:
        cases = json.loads(Path('samples/cases.json').read_text(encoding='utf-8'))
        for case in cases:
            with self.subTest(case=case['name']):
                self.assert_verdict(case['page'], case['answer'], case['verdict'])

    def test_parenthesized_signs(self) -> None:
        for quote in ('(1,496)', 'Loss(1,496)'):
            for value, verdict in ((-1496, 'pass'), (1496, 'fail:value_in_quote')):
                with self.subTest(quote=quote, value=value):
                    self.assert_verdict('in millions ' + quote, self.answer(quote, value), verdict)

    def test_parenthesized_number_followed_by_text(self) -> None:
        quote = 'Loss(1,496)abc'
        for value, verdict in ((-1496, 'pass'), (1496, 'fail:value_in_quote')):
            with self.subTest(value=value):
                self.assert_verdict('in millions ' + quote, self.answer(quote, value), verdict)

    def test_parenthesized_number_exceeds_decimal_precision(self) -> None:
        quote = '(123456789012345678901234567890)'
        page = 'in millions ' + quote
        self.assert_verdict(page, self.answer(quote, -123456789012345678901234567890), 'pass')
        self.assert_verdict(page, self.answer(quote, quote), 'pass')
        self.assert_verdict(page, self.answer(quote, -123456789012345678901234567900), 'fail:value_in_quote')

    def test_attached_sign_fails_closed(self) -> None:
        for value in (1496, -1496):
            self.assert_verdict('in millions Loss-1496', self.answer('Loss-1496', value), 'fail:value_in_quote')
        self.assertEqual(tokens('Loss-1496'), [])

    def test_separated_sign(self) -> None:
        for value, verdict in ((-1496, 'pass'), (1496, 'fail:value_in_quote')):
            self.assert_verdict('in millions Loss -1496', self.answer('Loss -1496', value), verdict)

    def assert_bad_json(self, pages: str, answers: str) -> None:
        out, err = io.StringIO(), io.StringIO()
        with patch('pathlib.Path.read_text', side_effect=[pages, answers]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(['pages', 'answers'])
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), '')
        self.assertTrue(err.getvalue())

    def test_nan_json(self) -> None:
        self.assert_bad_json('{}', '[NaN]')

    def test_infinity_json(self) -> None:
        self.assert_bad_json('{}', '[Infinity]')

    def test_negative_infinity_json(self) -> None:
        self.assert_bad_json('-Infinity', '[]')

    def test_decimal_exponent_out_of_range(self) -> None:
        self.assert_bad_json('{}', '[1e999999999999999999999]')

    def test_whitespace_and_formats(self) -> None:
        self.assert_verdict('in millions\nSales  $1,496.50', self.answer('Sales $1,496.50', '1,496.50'), 'pass')

    def test_sentence_punctuation(self) -> None:
        self.assert_verdict('in millions Sales 23.', self.answer('Sales 23.', 23), 'pass')

    def test_percentage_is_not_a_scaled_amount(self) -> None:
        for percent in ('23%', '23 %', '23％', '(23)%', '23 percent',
                        '23 percentage points', '23 Percentage Points'):
            with self.subTest(percent=percent):
                value = -23 if percent.startswith('(') else 23
                self.assert_verdict('in millions Gross margin ' + percent,
                                    self.answer('Gross margin ' + percent, value),
                                    'fail:value_in_quote')
        self.assert_verdict('in millions Gross margin 23%',
                            self.answer('Gross margin 23', 23), 'fail:value_in_quote')
        self.assert_verdict('in millions Margin 23%; Sales 23',
                            self.answer('Sales 23', 23), 'pass')
        self.assert_verdict('in millions\nSales 23\n% change 4',
                            self.answer('Sales 23', 23), 'pass')
        self.assert_verdict('in millions\nSales 23\n% change 4',
                            self.answer('Sales 23 % change', 23), 'pass')
        self.assert_verdict('in millions Sales 23 percentagescore',
                            self.answer('Sales 23', 23), 'pass')
        self.assert_verdict('in millions Sales 23 Percentage change 4%',
                            self.answer('Sales 23', 23), 'pass')
        # A same-line table label is indistinguishable from a unit suffix here.
        # Do not accept a possibly percentage-based value as a scaled amount.
        self.assert_verdict('in millions Sales 23 Percentage points 4',
                            self.answer('Sales 23', 23), 'fail:value_in_quote')

    def test_quote_must_contain_whole_page_number(self) -> None:
        for page, quote, value in (
            ('Sales 23.5', 'Sales 23', 23),
            ('Loss (1,496)', '1,496', 1496),
            ('Sales 123', '23', 23),
            ('Sales -23', '23', 23),
            ('Sales −23', '23', 23),
        ):
            with self.subTest(page=page, quote=quote):
                self.assert_verdict('in millions ' + page, self.answer(quote, value), 'fail:value_in_quote')
        self.assert_verdict('in millions Sales 23.5; Sales 23', self.answer('Sales 23', 23), 'pass')

    def test_unicode_minus(self) -> None:
        self.assert_verdict('in millions Sales −23', self.answer('Sales −23', -23), 'pass')
        self.assert_verdict('in millions Sales −23', self.answer('Sales −23', 23), 'fail:value_in_quote')
        self.assert_verdict('in millions Sales −23', self.answer('Sales −23', '−23'), 'pass')

    def test_json_decimal_precision(self) -> None:
        pages = '{"1":"in millions Sales 1"}'
        answers = '[{"value":1.0000000000000001,"scale":"millions","page":1,"quote":"Sales 1","units_quote":"in millions","column_quote":null}]'
        out, err = io.StringIO(), io.StringIO()
        with patch('pathlib.Path.read_text', side_effect=[pages, answers]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(['pages', 'answers']), 1)
        self.assertIn('1: fail:value_in_quote', out.getvalue())
        self.assertEqual(err.getvalue(), '')

    def test_not_found_and_summary(self) -> None:
        code, out, _ = self.run_cli({}, ['not_found', {'status': 'not_found'}, {'not_found': True}])
        self.assertEqual(code, 0)
        self.assertEqual(out, '1: pass\n2: pass\n3: pass\nSummary: 3 pass, 0 fail, 0 ambiguous\n')

    def test_bad_inputs(self) -> None:
        for args in ([], ['one'], ['--bad', 'x'], ['a', 'b', 'c']):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(args), 2)
            self.assertEqual(out.getvalue(), '')
            self.assertTrue(err.getvalue())
        for pages, answers in (([], []), ({1: 'x'}, []), ({'1': 2}, []), ({}, {})):
            code, out, err = self.run_cli(pages, answers)
            self.assertEqual((code, out), (2, ''))
            self.assertTrue(err)
        for error in (FileNotFoundError(), IsADirectoryError(), PermissionError()):
            out, err = io.StringIO(), io.StringIO()
            with patch('pathlib.Path.read_text', side_effect=error), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(['a', 'b']), 2)
            self.assertEqual(out.getvalue(), '')
            self.assertTrue(err.getvalue())
        self.assert_bad_json('{', '[]')

    def test_invalid_answer_fields(self) -> None:
        for field, value in (('value', True), ('value', float('nan')), ('value', '1,23'), ('page', True), ('quote', ' '), ('scale', 'units'), ('units_quote', 1), ('column_quote', 1)):
            answer = self.answer('Sales 23', 23)
            answer[field] = value
            with self.subTest(field=field, value=value):
                self.assert_verdict('in millions Sales 23', answer, 'fail:parse')


if __name__ == '__main__':
    unittest.main()
