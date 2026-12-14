Feature: dynamic

  Python's dynamic values in the lift: what the lift cannot type is held as a
  PyValue, and x.name on such a value reads the field of that name.

  @UP-17 @build
  Scenario: Every function of model/dynamic.py that the lift admits holds a parameter or field with no modelled type as a PyValue and answers, on every sampled state and input, what CPython answered: an untyped parameter, a field __init__ sets from one, x.name read as the field of that name on an object sampled as a dict of its fields, through two objects, and a PyValue returned where the annotation names a plain type, read as that type; a field read on an int is not lifted
    Given the definitions python -m uopython model writes into app/src/Dynamic.lex.tex from model/dynamic.py
    When prism-code check has Lean's kernel prove every v_ theorem of Dynamic
    Then each lifted function answers each sampled state and input as CPython did
    And model/dynamic.frontier.toml records width as residue with the cause that a field is read on a value that is not a PyValue
    And each lifted row that reads a field records the divergence that objects are sampled as dicts of their fields
