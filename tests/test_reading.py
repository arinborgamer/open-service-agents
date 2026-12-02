import unittest

from open_service_agents.reading import blank_field, blocks


class ReadingTests(unittest.TestCase):
    def test_real_answers_and_citations_are_not_blank_fields(self):
        self.assertIsNone(blank_field('- Source: [S1]'))
        self.assertIsNone(blank_field('- Owner: Alice'))
        self.assertIsNone(blank_field('- Quote: [actual quotation]'))
        self.assertEqual(blank_field('- **Shot location:** [Your location]')['label'],'Shot location')

    def test_fields_keep_labels_hints_and_order_across_blank_lines(self):
        result=blocks('### Shot list\n- Frame: [Choose a frame]\n\n- Lens: ____\n\n### Review\nCheck focus.')
        self.assertEqual([b['kind'] for b in result],['heading','fields','heading','paragraph'])
        self.assertEqual([f['label'] for f in result[1]['items']],['Frame','Lens'])
        self.assertEqual(result[1]['items'][0]['hint'],'Choose a frame')

    def test_fenced_code_is_not_parsed_as_a_form_or_heading(self):
        for fence in ('```','~~~~'):
            result=blocks(f'{fence}markdown\n# Example\n- Owner: [Your name]\n{fence}\nNext step.')
            self.assertEqual([b['kind'] for b in result],['code','paragraph'])
            self.assertIn('# Example',result[0]['text'])

    def test_unclosed_fence_keeps_its_literal_contents(self):
        self.assertEqual(blocks('```\n<script>bad</script>'),[{'kind':'code','text':'<script>bad</script>'}])

    def test_tracker_rows_become_named_fields_but_filled_rows_do_not(self):
        result=blocks('- Row 1 - Task: [Fill in task] | Owner: [Name the owner]\n- Row 2 - Task: Record audio | Owner: Alex')
        self.assertEqual([f['label'] for f in result[0]['items']],['Row 1 · Task','Row 1 · Owner'])
        self.assertEqual(result[1]['kind'],'bullet')

    def test_editorial_copy_is_not_confused_with_actual_answer_prompts(self):
        self.assertIsNotNone(blank_field('- Next review: [Specify when to review]'))
        self.assertIsNotNone(blank_field('- Observation: [Note what happened]'))
        self.assertIsNone(blank_field('- Story: [insert creator story]'))

    def test_oversized_row_labels_remain_prose_instead_of_unbounded_field_cards(self):
        for number,label in (('9'*3000,'Task'),('12345','x'*159)):
            result=blocks('- Row '+number+' - '+label+': [Your task] | Owner: [Name the owner]')
            self.assertEqual(result[0]['kind'],'bullet')
