Feature: self-lift

  The lift applied to UOPython's own source: every admitted function becomes a
  LexLean definition, held to CPython's answers by Lean's kernel.

  @UP-09 @build
  Scenario: Every function of UOPython's own source that the lift admits is a LexLean definition over the PyInt and PyStr models that answers, on every sampled input, what CPython answered
    Given the definitions python -m uopython model writes into app/src/Lifted.lex.tex
    When prism-code check has Lean's kernel prove every v_ theorem of Lifted
    Then each lifted function answers each sampled input as CPython did
    And frontier.toml records every other function with the construct that stops it
