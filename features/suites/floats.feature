Feature: floats

  Python floats in the lift: each is the IEEE 754 double CPython holds, and
  each float answer is checked to be the same double, bit for bit.

  @UP-16 @build
  Scenario: Every function of model/floats.py that the lift admits is a LexLean definition over PyFloat that answers, on every sampled state and input, what CPython answered, a float result being the same double bit for bit: true division of floats and of ints, sums and products, comparison with ints and floats, int, round to an int and to places, abs, min and max, a dataclass that holds floats, changes one and writes them into a dict; a function that takes the str of a float is not lifted
    Given the definitions python -m uopython model writes into app/src/Floats.lex.tex from model/floats.py
    When prism-code check has Lean's kernel prove every v_ theorem of Floats
    Then each lifted function answers each sampled state and input as CPython did
    And model/floats.frontier.toml records label as residue with the cause that the str of a float is outside the lift
    And each lifted row that divides records the divergence that x / 0 answers nan where Python raises ZeroDivisionError
