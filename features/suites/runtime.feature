Feature: runtime

  The runtime models the lift translates into: PyInt, PyStr and PyValue, held
  to CPython's own answers.

  @UP-10 @build
  Scenario: PyValue, the model of Python's dynamic values, answers as CPython does on dict equality regardless of order, True equal to 1, an empty dict unequal to an empty list, in-place key replacement, append, negative indexing, membership in dicts and lists, and truth
    Given the model in app/src/PyValue.lex.tex
    When prism-code check has Lean's kernel prove PyValue.dict_equality_ignores_order
    Then {"a": 1, "b": [1, "x"]} equals {"b": [1, "x"], "a": True}, as CPython answers
    And every other UP-10 theorem states CPython's answer for its case
