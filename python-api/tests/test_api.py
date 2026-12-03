"""Small regression checks for the Python bridge; run with `python -m unittest discover -s python-api/tests` from repo root."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import app, DOCS, retrieve, ChatRequest, chat

class CampusCompassBridgeTests(unittest.TestCase):
    def test_same_corpus(self):
        self.assertEqual(len(DOCS), 36)
    def test_hold_clarification(self):
        response = chat(ChatRequest(message='I have a hold'))
        self.assertIn('What type of hold', response['answer'])
        self.assertEqual(response['topicId'], 'registration_holds')
    def test_paid_followup(self):
        response = chat(ChatRequest(message='I already paid', history=[{'role':'assistant','content':'A hold can affect registration','topicId':'registration_holds'}]))
        self.assertEqual(response['topicId'], 'payment_confirmation')
    def test_hold_remains_followup(self):
        response = chat(ChatRequest(message='What if the hold is still there?', history=[{'role':'assistant','content':'Check both the scholarship and the hold','topicId':'scholarship_vs_balance'}]))
        self.assertEqual(response['topicId'], 'financial_hold')
    def test_registration(self):
        response = chat(ChatRequest(message='How do I register for classes?'))
        self.assertEqual(response['topicId'], 'registration')
        self.assertIn('Schedule Planner', response['answer'])
    def test_compound(self):
        response=chat(ChatRequest(message='My scholarship is missing and I have a registration hold. What do I do?'))
        self.assertEqual(len(response['sources']), 2)
    def test_privacy(self):
        response=chat(ChatRequest(message='My SSN is 123-45-6789'))
        self.assertEqual(response['intent'], 'out-of-scope')
    def test_no_topic(self):
        self.assertIsNone(retrieve('xylophone quasars'))

if __name__ == '__main__':
    unittest.main()
