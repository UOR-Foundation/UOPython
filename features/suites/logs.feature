Feature: logs

  Log lines as outputs (io-log): a function whose only effect is logging lifts
  as its value and its log, and both are checked against CPython.

  @UP-19 @build
  Scenario: Every function of model/logs.py that the lift admits has log lines as its only effect and lifts as two definitions, its value and its log, each answering on every sampled input what CPython answered: the value it returned, and in order the [level, message] of each log call and the [print, values] of each print, through a branch, a loop and a lookup; a call of a function that logs is not lifted, and a log call with format arguments stays an effect
    Given the definitions python -m uopython model writes into app/src/Logs.lex.tex from model/logs.py
    When prism-code check has Lean's kernel prove every v_ theorem of Logs
    Then each lifted function and its log answer each sampled input as CPython did
    And model/logs.frontier.toml records caller as residue with the cause that it calls a function that logs
    And model/logs.frontier.toml records noisy as an effect
