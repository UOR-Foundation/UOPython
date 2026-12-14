Feature: classes

  Class state in the lift: a class's plain fields are a record, a property is a
  getter over it, and a method that writes fields is a transition.

  @UP-13 @build
  Scenario: Every method of model/classes.py that the lift admits is a LexLean definition over its class's record that answers, on every sampled state and input, what CPython answered: dataclass fields and the fields __init__ sets as a record, a property as a getter read as self.name, a method that writes fields as a transition to the next record, and a loop over a field
    Given the definitions python -m uopython model writes into app/src/Classes.lex.tex from model/classes.py
    When prism-code check has Lean's kernel prove every v_ theorem of Classes
    Then each lifted method answers each sampled state and input as CPython did
    And model/classes.frontier.toml records Meter.scaled, which reads a field __init__ sets by unpacking a tuple, as residue with the cause that the field is outside the class's record
