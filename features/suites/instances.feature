Feature: instances

  Instances of the project's own classes in the lift: opaque values that a
  function may hold, count, key and test against None, and nothing else.

  @UP-14 @build
  Scenario: Every method of model/instances.py that the lift admits holds instances of the project's classes as opaque values and answers, on every sampled state and input, what CPython answered: a dict or list of instances is counted, keyed, indexed and iterated, and an instance is returned or tested against None; a method that compares an instance or takes its truth is not lifted
    Given the definitions python -m uopython model writes into app/src/Instances.lex.tex from model/instances.py
    When prism-code check has Lean's kernel prove every v_ theorem of Instances
    Then each lifted method answers each sampled state and input as CPython did
    And model/instances.frontier.toml records Registry.same and Registry.active as residue with the cause that an instance is opaque
    And each lifted row that reads an instance records the divergence that the vectors sample instances as plain values
