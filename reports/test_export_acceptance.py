
from datetime import date

from django.test import TestCase

from reports.additional_export_services import get_additional_report


class AdditionalReportServiceAcceptanceTests(TestCase):

    def setUp(self):
        self.start_date = date(2026, 1, 1)
        self.end_date = date(2026, 12, 31)

        self.report_types = [
            'property-register',
            'assessment-register',
            'outstanding-balances',
            'collection-register',
            'financial-ledger',
        ]

    def test_all_additional_reports_generate_valid_structure(self):

        for report_type in self.report_types:

            with self.subTest(report_type=report_type):

                report = get_additional_report(
                    report_type,
                    self.start_date,
                    self.end_date,
                )

                self.assertIsInstance(report, dict)

                self.assertIn('title', report)
                self.assertIn('columns', report)
                self.assertIn('rows', report)
                self.assertIn('summary', report)

                self.assertTrue(report['title'])
                self.assertTrue(report['columns'])

                for column in report['columns']:
                    self.assertIn('label', column)
                    self.assertIn('width', column)

                for row in report['rows']:
                    self.assertIn('cells', row)

                    self.assertEqual(
                        len(row['cells']),
                        len(report['columns']),
                        f'Incorrect column count in {report_type}',
                    )

                for item in report['summary']:
                    self.assertIn('label', item)
                    self.assertIn('value', item)

    def test_financial_ledger_requires_date_range(self):

        with self.assertRaises(ValueError):
            get_additional_report(
                'financial-ledger',
                None,
                None,
            )

    def test_invalid_report_type_is_rejected(self):

        with self.assertRaises(ValueError):
            get_additional_report(
                'invalid-report',
                self.start_date,
                self.end_date,
            )
