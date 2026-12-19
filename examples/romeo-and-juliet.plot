# Romeo and Juliet, by William Shakespeare (c. 1595). No diagnostics.
#
# The tragedy runs on one fact: Juliet's death is feigned. The Friar and
# Juliet learn it; Romeo never does. Add `romeo uses feigned` to the tomb
# scene and plotc will tell you who knew and who did not.
story "Romeo and Juliet"
protagonist juliet

character romeo
character juliet
character tybalt
character mercutio
character benvolio
character prince "Prince Escalus"
character friar "Friar Laurence"
character nurse
character capulet "Juliet's father"
character montague "Romeo's father"
character paris
character balthasar "Romeo's servant"

prop dagger "a blade as the last way out"
prop letter "the Friar's letter to Romeo"
prop poison "the apothecary's poison"
fact feigned "Juliet's death is feigned"
question feud "Can anything end the feud?"

act 1
scene brawl "Two households"
  beat opening
  cast tybalt, benvolio, prince, capulet, montague
  raise feud
  turn down

scene feast "The Capulet feast"
  beat inciting-incident
  cast romeo, juliet, tybalt
  turn up

act 2
scene balcony
  cast romeo, juliet
  turn up

scene wedding "Married in secret"
  beat lock-in
  cast romeo, juliet, friar, nurse
  turn up

act 3
scene duel "A plague on both your houses"
  beat midpoint
  cast romeo, mercutio, tybalt, benvolio
  mercutio dies
  tybalt dies
  turn down

scene dawn "Romeo is banished"
  cast romeo, juliet, nurse
  turn down

scene ultimatum "Marry Paris on Thursday"
  cast juliet, capulet, nurse
  juliet changes "stops confiding in the Nurse and defies her father"
  turn down

act 4
scene cell "The Friar's remedy"
  cast juliet, friar, paris
  setup dagger
  setup letter
  friar learns feigned
  juliet learns feigned
  turn up

scene potion
  cast juliet
  juliet uses feigned
  turn down

act 5
scene mantua "The news outruns the letter"
  beat crisis
  cast romeo, balthasar
  payoff letter
  setup poison
  turn down

scene tomb
  beat climax
  cast romeo, juliet, paris, friar
  paris dies
  payoff poison
  romeo dies
  payoff dagger
  juliet dies
  turn down

scene peace "A glooming peace"
  beat resolution
  cast prince, capulet, montague, friar
  answer feud
  turn up
