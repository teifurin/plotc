# Cinderella, after Charles Perrault (1697). A well-formed story: no diagnostics.
story "Cinderella"
protagonist ella

character ella "Cinderella"
character stepmother
character stepsisters "the two stepsisters"
character godmother "her fairy godmother"
character prince "the King's son"

prop slipper "the glass slippers"
prop midnight "the spell ends at midnight"
question who "Who is the stranger at the ball?"

act 1
scene hearth "Among the cinders"
  beat opening
  cast ella, stepmother, stepsisters
  turn down

scene invitation "The King's son gives a ball"
  beat inciting-incident
  cast ella, stepsisters
  turn down

scene garden "A pumpkin, six mice and a warning"
  beat lock-in
  cast ella, godmother
  setup slipper
  setup midnight
  turn up

act 2
scene ball "The unknown princess"
  cast ella, prince, stepsisters
  raise who
  turn up

scene stairs "The clock strikes twelve"
  beat midpoint
  cast ella, prince
  payoff midnight
  turn down

scene proclamation "He will marry the foot that fits"
  beat crisis
  cast prince
  turn up

act 3
scene fitting "Let me see if it will not fit me"
  beat climax
  cast ella, stepsisters
  ella changes "asks to try the slipper instead of staying silent"
  payoff slipper
  answer who
  turn up

scene wedding "She forgives them"
  beat resolution
  cast ella, prince, stepsisters
  turn up
