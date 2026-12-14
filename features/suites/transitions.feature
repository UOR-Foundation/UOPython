Feature: transitions

  A method that changes its object by calling another method that does: the
  state after each call is bound once, and the rest of the method reads it.

  @UP-21 @build
  Scenario: Every method of model/transitions.py that the lift admits changes its object's fields by calling, as a statement, another method that does, and leaves on every sampled state and input the fields CPython left: two calls in a row and a call in one branch; a transition called inside a loop is not lifted
    Given the definitions python -m uopython model writes into app/src/Transitions.lex.tex from model/transitions.py
    When prism-code check has Lean's kernel prove every v_ theorem of Transitions
    Then each lifted method leaves each sampled state and input as CPython did
    And model/transitions.frontier.toml records Counter.loop as residue with the cause that it calls a transition inside a loop
