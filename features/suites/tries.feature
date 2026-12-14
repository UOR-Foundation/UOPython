Feature: tries

  try and except in the lift: the lift has no model of raising, so a try is
  lifted as its body and its else, and an input on which CPython ran an except
  clause is not a vector.

  @UP-18 @build
  Scenario: Every function of model/tries.py that the lift admits lifts a try as its body and its else, and answers, on every sampled input on which CPython ran no except clause, what CPython answered: a body that returns, a body that assigns, an else clause, and a try inside a loop; inputs on which CPython ran an except clause are not vectors, and a try with finally is not lifted
    Given the definitions python -m uopython model writes into app/src/Tries.lex.tex from model/tries.py
    When prism-code check has Lean's kernel prove every v_ theorem of Tries
    Then each lifted function answers each sampled input on which CPython ran no except clause as CPython did
    And model/tries.frontier.toml records tidy as residue with the cause that a try has a finally clause
    And each lifted row with a try records the divergence that the lift answers as if nothing raised
