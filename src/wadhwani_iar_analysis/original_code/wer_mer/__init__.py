"""Selected word scorers from Fab AI's voice-ai-evaluation-framework.

Source: https://github.com/AI-for-Education/voice-ai-evaluation-framework
Revision: d45fbc906fb44fa2d06e880f785e60b4a657b24f
Files: src/evaluate/scoring/{metrics,dp_align,statistics}.py and src/reference/text.py
License: MIT (see LICENSE, public main f25f12830a8afca10dbc0b40b93df115e7c8218e).

Only word-level helpers are included. Imports are relative, alignment uses
Python lists, and pooling consumes Counts directly instead of a data frame.
WER calls JiWER's process_words directly, skipping its deprecated wrapper.
Normalisation also preserves combining marks outside the original ranges.
"""
