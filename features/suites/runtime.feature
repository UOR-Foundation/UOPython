Feature: runtime

  The runtime models the lift translates into: PyInt, PyStr, PyValue and PyFloat, held
  to CPython's own answers.

  @UP-10 @build
  Scenario: PyValue, the model of Python's dynamic values, answers as CPython does on dict equality regardless of order, True equal to 1, an empty dict unequal to an empty list, in-place key replacement, append, negative indexing, membership in dicts and lists, and truth
    Given the model in app/src/PyValue.lex.tex
    When prism-code check has Lean's kernel prove PyValue.dict_equality_ignores_order
    Then {"a": 1, "b": [1, "x"]} equals {"b": [1, "x"], "a": True}, as CPython answers
    And every other UP-10 theorem states CPython's answer for its case

  @UP-11 @build
  Scenario: PyValue iterates as CPython does: a dict by its keys in insertion order, a str by its characters, items as key and value pairs, values in insertion order, enumerate counting from zero, and range from start up to but not including stop, empty when stop does not exceed start
    Given the model in app/src/PyValue.lex.tex
    When prism-code check has Lean's kernel prove PyValue.a_dict_iterates_its_keys_in_insertion_order
    Then iterating {"b": 1, "a": 2} gives "b" then "a", and not "a" then "b", as CPython answers
    And every other UP-11 theorem states CPython's answer for its case

  @UP-15 @build
  Scenario: PyFloat, the model of Python's float as an IEEE 754 binary64 value held exactly, answers as CPython does: sums, differences, products and quotients round to the nearest double with ties to even, an int converts the same way, a result past the largest double is infinity, half the smallest is zero, negative zero equals zero, nan equals nothing, round to places reads the binary value, round takes a half to the even int, int truncates toward zero, an int divided by an int rounds the exact quotient, and an int beside a float is compared exactly
    Given the model in app/src/PyFloat.lex.tex
    When prism-code check has Lean's kernel prove PyFloat.a_tenth_and_two_tenths_rounds_up
    Then 0.1 + 0.2 is 0.30000000000000004 and does not equal 0.3, as CPython answers
    And every other UP-15 theorem states CPython's answer for its case
