# Medea, by Euripides (431 BC).
#
# plotc reports one error here, and it is the oldest complaint in dramatic
# criticism. Aristotle, Poetics ch. 15: the unravelling of a plot must arise
# out of the plot itself, "not be brought about by the deus ex machina, as in
# the Medea". The chariot of the Sun arrives in the last scene from nowhere.
story "Medea"
protagonist medea

character medea
character jason
character creon "King of Corinth"
character glauce "Creon's daughter, Jason's new bride"
character aegeus "King of Athens"
character children "Medea's two sons"

prop refuge "Aegeus swears to shelter Medea in Athens"
prop robe "the poisoned robe and crown"
prop chariot "the chariot of the Sun"
question revenge "How far will Medea go?"

scene abandoned "Jason has taken a new wife"
  beat opening
  cast medea, children
  raise revenge
  turn down

scene exile "Creon banishes her, and grants one day"
  beat inciting-incident
  cast medea, creon
  turn down

scene quarrel "Jason calls it prudence"
  cast medea, jason
  turn down

scene oath "A childless king passes by"
  beat lock-in
  cast medea, aegeus
  setup refuge
  turn up

scene plan "She will send gifts to the bride"
  beat midpoint
  cast medea
  setup robe
  turn up

scene truce "A false reconciliation"
  cast medea, jason, children
  turn up

scene resolve "She wavers, then decides"
  beat crisis
  cast medea, children
  medea changes "puts her revenge above her children"
  turn down

scene palace "The messenger's report"
  cast glauce, creon
  payoff robe
  glauce dies
  creon dies
  turn up

scene murder "Behind the doors"
  beat climax
  cast medea, children
  children dies
  answer revenge
  turn down

scene escape "Out of Jason's reach"
  beat resolution
  cast medea, jason
  payoff chariot
  payoff refuge
  turn up
