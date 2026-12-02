import unittest

from open_service_agents.learning import workbook_body, worksheet


class WorkbookTemplateTests(unittest.TestCase):
    def test_workbook_keeps_actual_fields_and_nested_template_but_not_next_section(self):
        chapter={'body':'Intro\n### Worksheet: Review memo\n#### Dated template\n- Review date: [Your date]\n- Owner: [Your name]\n### Limitations\nUnrelated closing section.',
                 'learning':{'outcome':'A completed memo','exercise':'Complete the memo','steps':['Write the date.'],
                             'checks':['The memo names an owner.'],'concepts':['Review']}}
        result=workbook_body(chapter)
        self.assertIn('Review date: [Your date]',result)
        self.assertIn('Owner: [Your name]',result)
        self.assertIn('#### Dated template',result)
        self.assertNotIn('Unrelated closing section',result)
        self.assertNotIn('Notes and result:',result)
        self.assertIn('The memo names an owner.',result)

    def test_older_chapter_without_template_retains_note_space(self):
        chapter={'body':'### Exercise\nRecord an observation.\n### Review\nCheck the observation.'}
        self.assertEqual(worksheet(chapter),'')
        self.assertIn('Notes and result:',workbook_body(chapter))
        self.assertIn('Record an observation.',workbook_body(chapter))

    def test_fenced_example_headings_are_skipped_and_real_template_fences_preserved(self):
        for fence in ('```','~~~~'):
            with self.subTest(fence=fence):
                chapter={'body':f'## Worked example\n{fence}markdown\n### Worksheet: completed example\nOwner: Alice\n{fence}\n'
                         f'## Worksheet\n{fence}markdown\n# Project template\n- Owner: ____\n{fence}\n## Review\nClosing checks.'}
                self.assertEqual(worksheet(chapter),f'{fence}markdown\n# Project template\n- Owner: ____\n{fence}')

    def test_indented_code_heading_is_not_a_worksheet(self):
        chapter={'body':'    ### Worksheet: example code\n    Owner: Alice\n\n## Worksheet\nOwner: ____'}
        self.assertEqual(worksheet(chapter),'Owner: ____')
