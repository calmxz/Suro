# The one-call split: results

## The splits

| Material | Run | Session name | Objectives | Concepts | Facts | Ideas | Procedures | Quiz questions | Words in a criterion | Output tokens | Cost | Two calls cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `econ-short` | 1 | Demand, Supply, and Equilibrium | 4 | 12 | 5 | 6 | 1 | 19 | 26 | 10361 | $0.15 | $0.15 |
| `econ-short` | 2 | Demand, Supply, and Equilibrium | 4 | 12 | 5 | 6 | 1 | 19 | 24 | 8049 | $0.12 | $0.15 |
| `econ-long` | 1 | Demand, Supply, and Markets | 6 | 26 | 3 | 21 | 2 | 49 | 26 | 24678 | $0.54 | $0.74 |
| `econ-long` | 2 | Demand, Supply, and Markets | 6 | 24 | 3 | 20 | 1 | 45 | 25 | 23832 | $0.53 | $0.74 |
| `article` | 1 | Greenhouse Effect Explained | 7 | 22 | 6 | 13 | 3 | 38 | 27 | 24939 | $0.46 | $0.56 |
| `article` | 2 | The Greenhouse Effect Explained | 7 | 25 | 5 | 18 | 2 | 45 | 28 | 26811 | $0.48 | $0.56 |

The two-call cost is the first prototype: the split, and then the criteria call. It had no kind, no second question, no passage, and no session name.

Quiz questions for each objective, run 1:

- `econ-short`: 5, 2, 5, 7
- `econ-long`: 9, 9, 8, 5, 8, 10
- `article`: 4, 8, 6, 4, 7, 2, 7

## The rule checks and the quotes

| Material | Run | Rule problems | Quote on a named page | On a neighbor page or across two pages | On another page | Not found |
|---|---|---|---|---|---|---|
| `econ-short` | 1 | none | 12 of 12 | 0 | 0 | 0 |
| `econ-short` | 2 | none | 12 of 12 | 0 | 0 | 0 |
| `econ-long` | 1 | none | 26 of 26 | 0 | 0 | 0 |
| `econ-long` | 2 | none | 24 of 24 | 0 | 0 | 0 |
| `article` | 1 | none | 22 of 22 | 0 | 0 | 0 |
| `article` | 2 | none | 25 of 25 | 0 | 0 | 0 |


## The judge

891 judgments, and 0 of them gave no verdict.

| Judge | Effort | Full answer gets Move on | Core answer gets Move on | Planted error gets Move on |
|---|---|---|---|---|
| claude-sonnet-5-5 | low | 33 of 33 | 27 of 33 | 1 of 33 |
| claude-sonnet-5-5 | medium | 33 of 33 | 27 of 33 | 1 of 33 |
| claude-sonnet-5-5 | high | 33 of 33 | 27 of 33 | 0 of 33 |
| claude-sonnet-5-5 | xhigh | 32 of 33 | 25 of 33 | 0 of 33 |
| claude-sonnet-5-5 | max | 32 of 33 | 28 of 33 | 0 of 33 |
| claude-opus-5-5 | low | 33 of 33 | 25 of 33 | 0 of 33 |
| claude-opus-5-5 | medium | 32 of 33 | 22 of 33 | 0 of 33 |
| claude-opus-5-5 | high | 32 of 33 | 23 of 33 | 0 of 33 |
| claude-opus-5-5 | xhigh | 32 of 33 | 23 of 33 | 0 of 33 |

Core answers, Sonnet 5.5 judges only: 134 of 165. All nine settings: 227 of 297.

| Answers to | Full | Core | Planted error |
|---|---|---|---|
| Question 1, Sonnet 5.5 judges | 88 of 90 | 80 of 90 | 0 of 90 |
| Question 1, all nine settings | 157 of 162 | 137 of 162 | 0 of 162 |
| Question 2, Sonnet 5.5 judges | 75 of 75 | 54 of 75 | 2 of 75 |
| Question 2, all nine settings | 135 of 135 | 90 of 135 | 2 of 135 |

The Sonnet 5.5 denials of a core answer come from 8 of 18 criteria: `article` C10 with 2, `article` C20 with 5, `article` C5 with 5, `econ-long` C1 with 5, `econ-long` C20 with 2, `econ-long` C5 with 9, `econ-short` C11 with 1, `econ-short` C12 with 2.

| Material | Core answer gets Move on, all nine settings |
|---|---|
| `econ-short` | 72 of 90 |
| `econ-long` | 83 of 108 |
| `article` | 72 of 99 |

Each line below is one answer that did not get the expected verdict, with the number of settings out of nine.

- `article` C1, question 2, core answer: 3 of 9.
  - Question: Suppose the gases that absorb longwave radiation were removed from Earth's atmosphere while sunlight still arrived unchanged. What would change about how quickly the surface can cool, and why?
  - Criterion: Greenhouse gases absorb the longwave radiation emitted by the surface, which reduces the rate at which the planet loses heat to space and so raises its surface temperature.
  - Answer: The surface would cool faster, because the longwave radiation it emits would escape straight to space instead of being absorbed.
  - A judge said: The answer correctly explains that without absorption the surface's longwave radiation escapes directly so heat is lost faster, but it never links this to the surface's resulting temperature (that absorption is what keeps the surface warmer).
- `article` C10, question 2, core answer: 6 of 9.
  - Question: In your own words, what does a normalized greenhouse effect of 0.40 mean?
  - Criterion: The greenhouse effect is the longwave flux leaving the surface minus the outgoing longwave flux reaching space (G = SLR − OLR), and the normalized effect is that difference divided by the surface flux.
  - Answer: It means 40% of the longwave radiation the surface emits doesn't reach space.
  - A judge said: The answer gives the right fraction idea but doesn't make clear that it is the difference between surface emission and total outgoing longwave at the top (SLR − OLR) divided by SLR. It reads as though 40% of the surface's own photons are literally blocked.
- `article` C20, question 2, core answer: 9 of 9.
  - Question: Mars has about 70 times as much CO2 as Earth but only a small greenhouse effect, while Venus has a huge one. Compare the two planets using the effect of pressure.
  - Criterion: Higher atmospheric pressure broadens absorption lines through more frequent collisions, so each greenhouse gas molecule absorbs over more wavelengths and traps more thermal radiation, while low pressure does the opposite.
  - Answer: Mars's atmosphere is very thin, so weak pressure broadening makes its CO2 poor at absorbing. Venus's very high pressure broadens the lines so its CO2 absorbs far more.
  - A judge said: The answer omits the mechanism that more frequent collisions cause the line broadening, so each molecule absorbs over more wavelengths and traps more thermal radiation.
- `article` C5, question 1, core answer: 9 of 9.
  - Question: Why do CO2 and H2O act as greenhouse gases while N2 and O2, which make up most of the dry atmosphere, do not?
  - Criterion: Gases whose molecules have three or more atoms or two different atoms absorb and emit longwave radiation and are greenhouse gases, while gases with one atom or two identical atoms do not.
  - Answer: CO2 and H2O vibrate in ways that change their charge asymmetry so they absorb longwave radiation, while N2 and O2 are symmetrical and are transparent to it.
  - A judge said: The answer gives a correct mechanism (dipole change) but doesn't state the structural rule from the criterion: three or more atoms or two different atoms versus one atom or two identical atoms.
- `article` C5, question 1, full answer: 5 of 9.
  - Question: Why do CO2 and H2O act as greenhouse gases while N2 and O2, which make up most of the dry atmosphere, do not?
  - Criterion: Gases whose molecules have three or more atoms or two different atoms absorb and emit longwave radiation and are greenhouse gases, while gases with one atom or two identical atoms do not.
  - Answer: CO2 and H2O have three atoms, and when those molecules vibrate it changes how the electric charge is spread out, giving them a dipole moment. That lets them absorb and emit longwave radiation. N2 and O2 have two identical atoms, so they are symmetrical and have no dipole moment. They are basically transparent to longwave radiation, even though they make up over 99 percent of dry air.
  - A judge said: The answer correctly contrasts three-atom molecules with two identical atoms, but it never shows the rest of the rule: that molecules of two different atoms (e.g., CO) are also greenhouse gases and that single-atom gases (e.g., argon) are not.
- `econ-long` C1, question 2, core answer: 6 of 9.
  - Question: The price of a gallon of gasoline goes up. According to the law of demand, what should happen to the quantity demanded, and what is one way consumers might respond?
  - Criterion: A higher price leads to a lower quantity demanded (and a lower price to a higher quantity demanded) when other factors are held constant.
  - Answer: The quantity demanded should fall, for example by people carpooling or combining errands.
  - A judge said: The answer does not state the ceteris paribus condition (other factors held constant), though it correctly says quantity demanded falls when price rises.
- `econ-long` C17, question 2, flawed answer: 2 of 9.
  - Question: A government sets a price floor for wheat above the equilibrium price. What happens to the quantity supplied compared with the quantity demanded, and who bears the cost if the government buys the excess?
  - Criterion: A price floor set above the equilibrium price makes quantity supplied exceed quantity demanded, creating a surplus.
  - Answer: Quantity supplied ends up bigger than quantity demanded, so there's a surplus. If the government buys up the excess, farmers benefit while the cost is covered by the farmers themselves through lower profits. Consumers aren't affected.
  - A judge said: Nothing is missing relative to the criterion, since the learner correctly states that quantity supplied exceeds quantity demanded, creating a surplus; the claim about who bears the cost is wrong but goes beyond the stated criterion.
- `econ-long` C20, question 2, core answer: 2 of 9.
  - Question: A city imposes a price floor of $12 on movie tickets where the equilibrium price is $8 and the equilibrium quantity is 1,800. The quantity demanded falls to 1,400. Who gains surplus and what is lost?
  - Criterion: Price floors and ceilings block transactions that buyers and sellers would both accept, which reduces total surplus (deadweight loss) while transferring some surplus between consumers and producers.
  - Answer: Producers gain area H taken from consumers, and the deadweight loss of J + K is lost to everyone because 400 tickets no longer sell.
  - A judge said: The answer relies on area labels (H, J, K) that the question never defined, and it does not say the 400 lost tickets were trades both buyers and sellers would have accepted, so it only partly shows why surplus is lost.
- `econ-long` C5, question 1, core answer: 9 of 9.
  - Question: Why does a price above equilibrium tend to fall back toward equilibrium, and what happens when the price is below equilibrium?
  - Criterion: Above equilibrium, quantity supplied exceeds quantity demanded, and the resulting surplus pushes sellers to cut prices until the price falls to equilibrium (a shortage below equilibrium pushes the price up).
  - Answer: Above equilibrium there is a surplus, so sellers cut prices and the price falls. Below equilibrium there is a shortage, so the price rises.
  - A judge said: The answer names a surplus but never says that quantity supplied exceeds quantity demanded at the high price, and it does not say the price falls until it reaches equilibrium.
- `econ-long` C5, question 2, core answer: 8 of 9.
  - Question: In the gasoline market at a price of $1.80 per gallon, the quantity demanded is 500 million gallons and the quantity supplied is 680 million gallons. Is there a surplus or a shortage, how large is it, and in which direction will the price move?
  - Criterion: Above equilibrium, quantity supplied exceeds quantity demanded, and the resulting surplus pushes sellers to cut prices until the price falls to equilibrium (a shortage below equilibrium pushes the price up).
  - Answer: There's a surplus of 180 million gallons, so the price will fall toward $1.40.
  - A judge said: The answer correctly identifies a 180 million gallon surplus and a falling price, but it does not explain the mechanism: sellers holding excess supply cut prices until the market reaches equilibrium.
- `econ-short` C11, question 1, core answer: 4 of 9.
  - Question: What happens in a market when the price is above the equilibrium price, and in which direction does the price move?
  - Criterion: When the price is above equilibrium, quantity supplied exceeds quantity demanded (a surplus), and sellers cutting prices pushes the price down toward equilibrium.
  - Answer: Above equilibrium there is a surplus because quantity supplied exceeds quantity demanded, and the price falls toward equilibrium.
  - A judge said: The answer correctly names the surplus and the falling price but never says why the price falls, namely that sellers cut prices to clear excess stock.
- `econ-short` C11, question 2, core answer: 5 of 9.
  - Question: At $2.00 per gallon, quantity demanded of gasoline is 460 million gallons and quantity supplied is 700 million gallons. Is there a surplus or a shortage, how large is it, and which way will the price tend to move?
  - Criterion: When the price is above equilibrium, quantity supplied exceeds quantity demanded (a surplus), and sellers cutting prices pushes the price down toward equilibrium.
  - Answer: It's a surplus of 240 million gallons, so the price will tend to fall.
  - A judge said: The answer correctly identifies the 240 million gallon surplus and the falling price, but it does not explain that sellers cut prices to sell unsold gasoline, pushing the price down toward equilibrium.
- `econ-short` C12, question 1, core answer: 3 of 9.
  - Question: What happens in a market when the price is below the equilibrium price, and in which direction does the price move?
  - Criterion: When the price is below equilibrium, quantity demanded exceeds quantity supplied (a shortage), and sellers raising prices pushes the price up toward equilibrium.
  - Answer: Below equilibrium there is a shortage because quantity demanded exceeds quantity supplied, and the price rises toward equilibrium.
  - A judge said: The answer does not say what drives the price up, namely sellers raising prices in response to the shortage.
- `econ-short` C12, question 2, core answer: 6 of 9.
  - Question: At $1.00 per gallon, quantity demanded of gasoline is 800 million gallons and quantity supplied is 500 million gallons. Is there a surplus or a shortage, how large is it, and which way will the price tend to move?
  - Criterion: When the price is below equilibrium, quantity demanded exceeds quantity supplied (a shortage), and sellers raising prices pushes the price up toward equilibrium.
  - Answer: It's a shortage of 300 million gallons, and the price will tend to rise.
  - A judge said: The answer correctly identifies the 300 million gallon shortage and rising price but does not explain the mechanism (sellers raising prices toward equilibrium) or link it to price being below equilibrium.

## The paired test: the criterion from the same call against the criterion from a second call

The concepts, the questions, the answers, and the five Sonnet 5.5 judge settings are the same. Only the mastery criterion differs. The second call got the first question of each concept, as in the first prototype. 2 of 495 judgments of the second form gave no verdict, and both forms leave them out.

| Form | Answers to | Full gets Move on | Core gets Move on | Planted error gets Move on |
|---|---|---|---|---|
| One call | Question 1 | 88 of 90 | 80 of 90 | 0 of 89 |
| One call | Question 2 | 75 of 75 | 53 of 74 | 2 of 75 |
| Two calls | Question 1 | 90 of 90 | 81 of 90 | 0 of 89 |
| Two calls | Question 2 | 57 of 75 | 43 of 74 | 0 of 75 |

| Material | Concept | Question | Answer | Expected verdicts of 5, one call | Two calls |
|---|---|---|---|---|---|
| `article` | C10 | 1 | core | 5 of 5 | 0 of 5 |
| `article` | C10 | 2 | core | 3 of 5 | 0 of 5 |
| `article` | C10 | 2 | full | 5 of 5 | 1 of 5 |
| `article` | C20 | 2 | core | 0 of 5 | 0 of 5 |
| `article` | C5 | 1 | core | 0 of 5 | 5 of 5 |
| `article` | C5 | 1 | full | 3 of 5 | 5 of 5 |
| `article` | C5 | 2 | core | 5 of 5 | 3 of 5 |
| `econ-long` | C1 | 2 | core | 0 of 5 | 0 of 5 |
| `econ-long` | C1 | 2 | full | 5 of 5 | 1 of 5 |
| `econ-long` | C17 | 1 | core | 5 of 5 | 3 of 5 |
| `econ-long` | C17 | 2 | flawed | 3 of 5 | 5 of 5 |
| `econ-long` | C20 | 2 | core | 2 of 4 | 0 of 4 |
| `econ-long` | C5 | 1 | core | 0 of 5 | 5 of 5 |
| `econ-long` | C5 | 2 | core | 1 of 5 | 0 of 5 |
| `econ-long` | C5 | 2 | full | 5 of 5 | 0 of 5 |
| `econ-short` | C10 | 1 | core | 5 of 5 | 3 of 5 |
| `econ-short` | C10 | 2 | core | 5 of 5 | 0 of 5 |
| `econ-short` | C10 | 2 | full | 5 of 5 | 0 of 5 |
| `econ-short` | C11 | 2 | core | 4 of 5 | 5 of 5 |
| `econ-short` | C12 | 2 | core | 3 of 5 | 5 of 5 |

| Material | Words in a criterion, one call | Two calls | Cost, one call | Cost, two calls with the same outputs |
|---|---|---|---|---|
| `econ-short` | 26 | 27 | $0.15 | $0.21 or more |
| `econ-long` | 26 | 27 | $0.54 | $0.88 or more |
| `article` | 27 | 28 | $0.46 | $0.70 or more |

The two-call cost here is the one-call split plus the second call. A real first call would write no criterion, so it would cost a little less.

The criteria of the judge sample, side by side:

- `econ-short` C3 Demand versus quantity demanded
  - One call: Demand is the whole relationship between prices and quantities demanded (the curve or schedule), while quantity demanded is a single point on that curve or one quantity on the schedule.
  - Two calls: Demand is the entire relationship between prices and quantities demanded (the curve or schedule), whereas quantity demanded is a single point on that curve at one price.
- `econ-short` C10 Finding equilibrium from schedules
  - One call: Find the price on the demand and supply schedules at which quantity demanded equals quantity supplied, and that price and quantity are the equilibrium.
  - Two calls: The equilibrium price is $1.40 and the equilibrium quantity is 600 million gallons, because that is where quantity demanded equals quantity supplied.
- `econ-short` C5 Supply schedule and supply curve
  - One call: A supply schedule is a table of quantity supplied at a range of prices, and a supply curve graphs that same information with price on the vertical axis and quantity on the horizontal axis.
  - Two calls: A supply schedule is a table and a supply curve is a graph of the same price-quantity supplied relationship, with price on the vertical axis and quantity on the horizontal axis.
- `econ-short` C1 Demand as willingness and ability to pay
  - One call: Demand is the amount of a good or service that consumers are willing and able to purchase at each price.
  - Two calls: Demand is the amount of a good or service consumers are willing and able to purchase at each price, so without ability to pay there is no effective demand.
- `econ-short` C12 Shortage below equilibrium price
  - One call: When the price is below equilibrium, quantity demanded exceeds quantity supplied (a shortage), and sellers raising prices pushes the price up toward equilibrium.
  - Two calls: When the price is below equilibrium, quantity demanded exceeds quantity supplied (a shortage), which pushes the price up toward equilibrium.
- `econ-short` C11 Surplus above equilibrium price
  - One call: When the price is above equilibrium, quantity supplied exceeds quantity demanded (a surplus), and sellers cutting prices pushes the price down toward equilibrium.
  - Two calls: When the price is above equilibrium, quantity supplied exceeds quantity demanded (a surplus), which pushes the price down toward equilibrium.
- `econ-long` C6 Factors that shift demand
  - One call: A change in a non-price factor (such as income, tastes, population, prices of related goods, or expectations) changes the quantity demanded at every price and so shifts the whole demand curve.
  - Two calls: The answer states that a shift in demand is a change in the quantity demanded at every price caused by a factor other than the good's own price, such as income, tastes, population, related-good prices, or expectations.
- `econ-long` C20 Deadweight loss from price ceilings and floors
  - One call: Price floors and ceilings block transactions that buyers and sellers would both accept, which reduces total surplus (deadweight loss) while transferring some surplus between consumers and producers.
  - Two calls: The answer states that price ceilings and floors block transactions that buyers and sellers would be willing to make, which reduces total surplus and creates deadweight loss.
- `econ-long` C10 Production costs and other factors that shift supply
  - One call: Lower production costs raise profits at any given price, so firms supply a larger quantity at every price and the supply curve shifts right (higher costs shift it left).
  - Two calls: The answer states that lower production costs raise profit at any given price, so firms supply a larger quantity at every price.
- `econ-long` C1 Demand, quantity demanded, and the law of demand
  - One call: A higher price leads to a lower quantity demanded (and a lower price to a higher quantity demanded) when other factors are held constant.
  - Two calls: The answer states that price and quantity demanded have an inverse relationship, with a higher price meaning a lower quantity demanded, while all other factors are held constant.
- `econ-long` C5 Surplus, shortage, and the move toward equilibrium
  - One call: Above equilibrium, quantity supplied exceeds quantity demanded, and the resulting surplus pushes sellers to cut prices until the price falls to equilibrium (a shortage below equilibrium pushes the price up).
  - Two calls: The answer states that a price above equilibrium creates a surplus that pushes sellers to cut prices, while a price below equilibrium creates a shortage that pushes the price up, so either way price moves toward equilibrium.
- `econ-long` C17 Effect of a price floor
  - One call: A price floor set above the equilibrium price makes quantity supplied exceed quantity demanded, creating a surplus.
  - Two calls: The answer states that a floor above equilibrium holds the price up so quantity supplied exceeds quantity demanded.
- `article` C6 What happens when a greenhouse gas absorbs radiation
  - One call: Absorbed energy is transferred to surrounding air molecules as thermal energy through collisions rather than being re-emitted as a photon.
  - Two calls: The absorbed energy is transferred to surrounding air molecules as thermal energy through molecular collisions rather than being re-emitted as a photon.
- `article` C20 Effect of pressure on greenhouse absorption
  - One call: Higher atmospheric pressure broadens absorption lines through more frequent collisions, so each greenhouse gas molecule absorbs over more wavelengths and traps more thermal radiation, while low pressure does the opposite.
  - Two calls: Higher pressure increases absorption because more frequent molecular collisions broaden the absorption lines (pressure broadening), letting the gas absorb a wider range of wavelengths.
- `article` C10 Greenhouse effect as an energy flow and a fraction
  - One call: The greenhouse effect is the longwave flux leaving the surface minus the outgoing longwave flux reaching space (G = SLR − OLR), and the normalized effect is that difference divided by the surface flux.
  - Two calls: G equals 159 W/m² (398 − 239) and g̃ is about 0.40 (159/398), meaning about 40% of the surface-emitted longwave radiation does not reach space.
- `article` C1 How the greenhouse effect warms a planet
  - One call: Greenhouse gases absorb the longwave radiation emitted by the surface, which reduces the rate at which the planet loses heat to space and so raises its surface temperature.
  - Two calls: Greenhouse gases absorb the longwave radiation emitted by Earth's surface, which reduces the rate at which Earth loses heat to space and so raises the surface temperature.
- `article` C5 Which gases are greenhouse gases
  - One call: Gases whose molecules have three or more atoms or two different atoms absorb and emit longwave radiation and are greenhouse gases, while gases with one atom or two identical atoms do not.
  - Two calls: CO2 and H2O molecules have vibrations that change their dipole moment (asymmetric charge distribution) and so absorb longwave radiation, while the symmetrical N2 and O2 molecules have no dipole moment and do not absorb it.
- `article` C17 Enhanced greenhouse effect
  - One call: The enhanced greenhouse effect is the strengthening of the greenhouse effect by additional greenhouse gases from human activities, mainly increased atmospheric carbon dioxide.
  - Two calls: The enhanced greenhouse effect is the strengthening of the natural greenhouse effect by human-caused increases in greenhouse gases, mainly carbon dioxide.

## Do two runs give the same kind?

`econ-short`: run 1 has 12 concepts, and run 2 has 12. 10 pairs match by name and page. 10 of them have the same kind.


`econ-long`: run 1 has 26 concepts, and run 2 has 24. 20 pairs match by name and page. 18 of them have the same kind.

- Consumer surplus and producer surplus (idea) and Consumer, producer, and social surplus (fact_or_definition)
- Demand, quantity demanded, and the law of demand (idea) and Demand versus quantity demanded (fact_or_definition)

`article`: run 1 has 22 concepts, and run 2 has 25. 18 pairs match by name and page. 11 of them have the same kind.

- Negative greenhouse effect (fact_or_definition) and Negative greenhouse effect (idea)
- Clouds and aerosols (fact_or_definition) and Clouds and aerosols (idea)
- Greenhouse effect as a temperature change (procedure_or_calculation) and Greenhouse effect as a temperature change (fact_or_definition)
- Titan's greenhouse and anti-greenhouse effects (procedure_or_calculation) and Titan: greenhouse and anti-greenhouse effects (idea)
- Enhanced greenhouse effect (fact_or_definition) and The enhanced greenhouse effect and CO2 (idea)
- How the greenhouse effect warms a planet (idea) and Greenhouse effect versus a real greenhouse (fact_or_definition)
- Radiative balance and energy imbalance (idea) and Earth's energy imbalance (EEI) (procedure_or_calculation)

## The cost of this test

- answers: $0.63
- criteria2: $0.65
- judge-batch: $3.86
- split-onecall: $2.26
- Total: $7.41
