Feature: loops

  Bounded loops in the lift: a for loop is a structural recursion over the value
  it iterates, and a while loop is lifted only when its measure is derived.

  @UP-12 @build
  Scenario: Every loop of model/loops.py that the lift admits is a LexLean structural recursion that answers, on every sampled input, what CPython answered: a for over a list, a dict, a str, items, enumerate or a range, with break, continue and return inside it, a comprehension, and a while whose measure the lift derives from its counter
    Given the definitions python -m uopython model writes into app/src/Loops.lex.tex from model/loops.py
    When prism-code check has Lean's kernel prove every v_ theorem of Loops
    Then each lifted loop answers each sampled input as CPython did
    And model/loops.frontier.toml records halving_steps, a while loop with no counter, as residue with the cause that its measure is not derived
