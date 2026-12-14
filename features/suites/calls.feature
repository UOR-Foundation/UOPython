Feature: calls

  Calls of the project's own functions with keyword arguments and with
  defaults left out.

  @UP-20 @build
  Scenario: Every function of model/calls.py that the lift admits calls the project's own functions with keyword arguments in any order and with literal defaults left out, and answers on every sampled state and input what CPython answered, through a function, a nested call and a method; a keyword the callee does not take, and a default that is not a literal, are not lifted
    Given the definitions python -m uopython model writes into app/src/Calls.lex.tex from model/calls.py
    When prism-code check has Lean's kernel prove every v_ theorem of Calls
    Then each lifted function answers each sampled state and input as CPython did
    And model/calls.frontier.toml records unknown and made as residue with the cause that stopped each
