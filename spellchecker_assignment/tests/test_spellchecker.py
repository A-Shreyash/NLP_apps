import unittest
from app import (check_text, edit_distance, is_adjacent_transposition, rank_candidates,
                 DEFAULT_WEIGHTS)


def words(result):
    return {i['word'].lower(): i for i in result['issues']}


class EditDistanceTests(unittest.TestCase):
    def test_insert_delete_substitute(self):
        self.assertEqual(edit_distance('cat', 'cats'), 1)
        self.assertEqual(edit_distance('cats', 'cat'), 1)
        self.assertEqual(edit_distance('cat', 'cut'), 1)

    def test_transposition(self):
        self.assertTrue(is_adjacent_transposition('teh', 'the'))
        self.assertFalse(is_adjacent_transposition('cat', 'dog'))


class NonWordTests(unittest.TestCase):
    def test_candidate_generated(self):
        issue = words(check_text('I recieved your email yesterday.'))['recieved']
        self.assertIn('received', [s['word'].lower() for s in issue['suggestions']])

    def test_ranking_scores_bounded_and_explained(self):
        ranked = rank_candidates('recieved', 'I', 'email')
        self.assertTrue(ranked)
        self.assertTrue(0 <= ranked[0]['score'] <= 1)
        self.assertTrue(ranked[0]['reason'])

    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(DEFAULT_WEIGHTS), 1.0)

    def test_hopeless_word_is_abstained(self):
        r = check_text('The qzxvbnmw is here.')
        for i in r['issues']:
            if i['word'].lower() == 'qzxvbnmw':
                self.assertEqual(i['suggestions'], [])


class RealWordTests(unittest.TestCase):
    def test_their_there(self):
        issue = words(check_text('Their is a problem in the report.'))['their']
        self.assertEqual(issue['suggestions'][0]['word'].lower(), 'there')

    def test_correct_usage_not_flagged(self):
        for s in ['They left their bags over there.', 'I think you are right.',
                  'It is more than enough and then we left.']:
            self.assertEqual(check_text(s)['issues'], [], s)

    def test_correct_confusion_words_not_flagged(self):
        # sentence not used while writing the rules
        self.assertEqual(check_text('I do not know whether it is sunny.')['issues'], [])
        r = check_text('I will lose the game if the knot is loose.')
        self.assertEqual(r['issues'], [])


class ProtectionTests(unittest.TestCase):
    def test_domain_terms(self):
        self.assertEqual(check_text('Python and Flask are used to build the API.')['issues'], [])

    def test_abbreviation_retained_with_reason(self):
        r = check_text('NASA and ISRO cooperate.')
        self.assertEqual(r['issues'], [])
        self.assertTrue(any(x['word'] == 'NASA' for x in r['retained']))

    def test_hyphenated_compound(self):
        self.assertEqual(check_text('This is a well-known state-of-the-art tool.')['issues'], [])

    def test_contraction(self):
        self.assertEqual(check_text("I can't say they're late.")['issues'], [])


class MultilingualTests(unittest.TestCase):
    def test_devanagari_and_romanised_hindi(self):
        r = check_text('नमस्ते, मुझे पानी चाहिए। Mujhe kal office jana hai.', multilingual=True)
        self.assertEqual(r['issues'], [])

    def test_english_typo_still_found_in_multilingual_mode(self):
        r = check_text('Mujhe yeh recieved email dikhao.', multilingual=True)
        self.assertIn('recieved', words(r))


class SafetyTests(unittest.TestCase):
    def test_original_never_modified(self):
        text = 'I recieved your email.'
        r = check_text(text)
        self.assertEqual(r['original'], text)
        self.assertEqual(r['corrected'], text)

    def test_empty_text(self):
        self.assertEqual(check_text('')['issues'], [])


if __name__ == '__main__':
    unittest.main()
