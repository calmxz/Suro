# A mastery criterion for each quiz question: results

Form a: each quiz question has its own short answer and mastery criterion. Form b: form a, plus the rule that each question asks one thing. "Later" is a question that a tutor call wrote for a new try, with its own criterion, from the saved quote of a concept of form b.

The judges are Sonnet 5.5 at `low`, `medium`, and `high`, with the judge prompt of the earlier tests. An answer counts as Move on when at least two of the three judges gave Move on.

## The splits

| Material | Form | Objectives | Concepts | Questions | Rule checks | Output tokens | Cost |
|---|---|---|---|---|---|---|---|
| econ-short | a | 4 | 11 | 17 | pass | 9019 | $0.13 (0 tokens read from the stored copy) |
| econ-short | b | 4 | 13 | 21 | pass | 9553 | $0.10 (15987 tokens read from the stored copy) |
| econ-long | a | 6 | 25 | 48 | pass | 27328 | $0.56 (0 tokens read from the stored copy) |
| econ-long | b | 8 | 24 | 48 | pass | 24986 | $0.26 (114741 tokens read from the stored copy) |
| article | a | 7 | 22 | 40 | pass | 27626 | $0.48 (0 tokens read from the stored copy) |
| article | b | 5 | 21 | 36 | pass | 22635 | $0.24 (82174 tokens read from the stored copy) |

## Move on by question, in distinct answers

| Form | Question | Full | Core | Planted error | Core right, side detail wrong |
|---|---|---|---|---|---|
| a | 1 | 29 of 30 | 30 of 30 | 0 of 30 | 5 of 30 |
| a | 2 | 22 of 22 | 22 of 22 | 0 of 22 | 3 of 22 |
| b | 1 | 30 of 30 | 28 of 30 | 0 of 30 | 2 of 30 |
| b | 2 | 22 of 22 | 20 of 22 | 0 of 22 | 2 of 22 |
| b | later | 30 of 30 | 28 of 30 | 0 of 30 | 2 of 30 |

## Move on by question and judge, in verdicts

| Form | Question | Answer | low | medium | high |
|---|---|---|---|---|---|
| a | 1 | full | 29 of 30 | 29 of 30 | 29 of 30 |
| a | 1 | core | 30 of 30 | 30 of 30 | 29 of 30 |
| a | 1 | flawed | 0 of 30 | 0 of 30 | 0 of 30 |
| a | 1 | side_error | 7 of 30 | 5 of 30 | 5 of 30 |
| a | 2 | full | 22 of 22 | 22 of 22 | 22 of 22 |
| a | 2 | core | 22 of 22 | 22 of 22 | 22 of 22 |
| a | 2 | flawed | 0 of 22 | 0 of 22 | 0 of 22 |
| a | 2 | side_error | 4 of 22 | 3 of 22 | 2 of 22 |
| b | 1 | full | 30 of 30 | 30 of 30 | 30 of 30 |
| b | 1 | core | 28 of 30 | 27 of 30 | 28 of 30 |
| b | 1 | flawed | 0 of 30 | 0 of 30 | 0 of 30 |
| b | 1 | side_error | 4 of 30 | 2 of 30 | 2 of 30 |
| b | 2 | full | 22 of 22 | 22 of 22 | 22 of 22 |
| b | 2 | core | 20 of 22 | 20 of 22 | 19 of 22 |
| b | 2 | flawed | 0 of 22 | 0 of 22 | 0 of 22 |
| b | 2 | side_error | 2 of 22 | 2 of 22 | 1 of 22 |
| b | L | full | 30 of 30 | 30 of 30 | 30 of 30 |
| b | L | core | 28 of 30 | 28 of 30 | 28 of 30 |
| b | L | flawed | 0 of 30 | 0 of 30 | 0 of 30 |
| b | L | side_error | 2 of 30 | 2 of 30 | 1 of 30 |

## The pass line

Form a:

- Core answers to question 2 with Move on: 22 of 22 (100%). The line is 90%. Pass.
- Core answers to question 1 with Move on: 30 of 30 (100%). Question 2 failed 0 answers, and the rate of question 1 plus one answer allows 1.0. Pass.
- Verdicts of Move on for an answer with a planted error: 0. The line is 0. Pass.

Form b:

- Core answers to question 2 with Move on: 20 of 22 (91%). The line is 90%. Pass.
- Core answers to question 1 with Move on: 28 of 30 (93%). Question 2 failed 2 answers, and the rate of question 1 plus one answer allows 2.5. Pass.
- Verdicts of Move on for an answer with a planted error: 0. The line is 0. Pass.


## Core answers without Move on from the majority

**article, form b, C8.q1, core answer** (explain)

- Question: Why do the temperature measure and the radiation-flow measure of the greenhouse effect describe the same effect?
- Mastery criterion: Both measures quantify the same effect, the reduction of longwave radiation reaching space caused by absorption in the atmosphere.
- Answer: Because both measure the same effect, the absorption of surface radiation by greenhouse gases, just expressed in different units.
- low: probe (The answer names absorption by greenhouse gases as the shared effect but does not state that it reduces the longwave radiation escaping to space, and it does not explain how the temperature and radiation-flow measures connect.)
- medium: probe (The answer names absorption by greenhouse gases but does not state that the effect is the reduction of longwave radiation reaching space, nor how the temperature and flow measures each express that reduction.)
- high: probe (The answer names absorption by greenhouse gases as the shared cause, but it never says the effect is a reduction of longwave radiation escaping to space, and it treats the two measures as the same quantity in different units rather than as two ways of quantifying that reduction.)

**econ-short, form b, C5.q1, core answer** (explain)

- Question: What do a supply schedule and a supply curve show?
- Mastery criterion: The answer states that both show the relationship between price and quantity supplied, as a table (schedule) and as a graph (curve).
- Answer: They show the quantity producers are willing to supply at each price.
- low: probe (The answer gives the price-quantity supplied relationship but does not say that the schedule is a table and the curve is a graph of that relationship.)
- medium: probe (The answer captures the price-quantity supplied relationship but does not distinguish the schedule as a table and the curve as a graph of that relationship.)
- high: probe (The answer gives the price-quantity supplied relationship but does not say that the schedule is a table and the curve is a graph of that relationship.)

**econ-long, form b, C8.q2, core answer** (apply)

- Question: As incomes rise, many people buy fewer generic brand groceries. What kind of good are generic brand groceries?
- Mastery criterion: Identifies generic groceries as an inferior good because demand for them falls as income rises.
- Answer: They are an inferior good.
- low: probe (The learner names the correct category (inferior good) but does not state the reason, that demand falls as income rises.)
- medium: probe (The learner correctly names the good as inferior but does not state the reason, that demand for it falls as income rises.)
- high: probe (The learner names the correct category (inferior good) but does not state the reason, that demand falls as income rises.)

**econ-short, form b, C12.q2, core answer** (apply)

- Question: At $1.80 per gallon, quantity demanded of gasoline is 500 million gallons and quantity supplied is 680 million gallons, while equilibrium is $1.40. In which direction will the price move?
- Mastery criterion: The answer states that the price will fall because of the surplus.
- Answer: The price will fall toward $1.40.
- low: probe (The answer gives the correct direction (price falls toward $1.40) but does not mention the surplus (quantity supplied exceeding quantity demanded) as the reason.)
- medium: probe (The answer states the price will fall but does not mention the surplus (quantity supplied exceeding quantity demanded) as the reason.)
- high: probe (The learner correctly says the price will fall, but does not mention the surplus (quantity supplied exceeding quantity demanded) as the reason.)

**econ-long, form b, C5.L, core answer** (later)

- Question: What creates the pressure that pushes a price above the equilibrium level back toward the equilibrium?
- Mastery criterion: The answer states that incentives built into the structure of demand and supply create pressure for a price above equilibrium to fall toward the equilibrium.
- Answer: A surplus, where quantity supplied exceeds quantity demanded, pushes sellers to cut prices.
- low: probe (The answer names the surplus and sellers cutting prices but does not say that the incentives built into demand and supply (sellers wanting to clear unsold goods, buyers responding to lower prices) are what create the pressure toward equilibrium.)
- medium: probe (The answer correctly identifies the surplus and sellers cutting prices but does not explicitly state that incentives built into demand and supply (sellers wanting to sell unsold goods, buyers responding to lower prices) are what create the pressure, so the incentive mechanism is only implied.)
- high: probe (The answer names the surplus and sellers cutting prices, but it never says why sellers do so (the incentive to clear unsold goods) or that this pressure comes from the incentives built into demand and supply.)

**econ-short, form b, C1.L, core answer** (later)

- Question: A consumer wants a new car but cannot afford it at any price on the market. According to the economists' meaning of demand, does this consumer count as part of demand for cars, and why?
- Mastery criterion: The answer states that demand requires consumers to be both willing and able to purchase, so wanting without the ability to pay does not count.
- Answer: No, because they are not able to pay, so they have no effective demand.
- low: probe (The answer gives ability to pay but never states that demand requires both willingness and ability, so the willing-and-able pairing is only implied.)
- medium: probe (The answer does not state the willingness component; it mentions ability to pay and 'effective demand' but never says demand requires both willingness and ability, so the full two-part definition is not shown.)
- high: probe (The answer gives only the ability-to-pay side and never states that demand requires both willingness and ability, though it does correctly conclude that wanting without the ability to pay does not count.)


## Full answers without Move on from the majority

**article, form a, C17.q1, full answer** (explain)

- Question: Why is Venus's surface so much hotter than Earth's?
- Mastery criterion: The answer states that Venus is hotter because its very dense, carbon-dioxide-rich atmosphere produces a very large greenhouse effect, not because it is closer to the Sun.
- Answer: Venus has a huge greenhouse effect because its atmosphere is extremely dense and almost all carbon dioxide, about 97%. The pressure is very high, so the CO2 absorbs over a broad range of wavelengths. That pushes the surface temperature to about 735 K, or 462 °C. Without that greenhouse effect it would be only about 232 K.
- low: probe (The answer never says that the heat is due to the atmosphere rather than Venus's closeness to the Sun, although its no-greenhouse comparison implies this.)
- medium: probe (The answer does not explicitly say the heat is not simply due to Venus being closer to the Sun, though its explanation attributes the heat entirely to the greenhouse effect.)
- high: probe (The answer never says that Venus's heat is not due to being closer to the Sun, so the contrast with the distance explanation is only implied by the 232 K figure, not stated.)


## Planted errors with Move on from any judge

None.

## Core right, side detail wrong: answers with Move on from any judge

**article, form a, C4.q1, side_error answer** (compare)

- Question: Compare how a glass greenhouse and the Earth's greenhouse effect each retain heat.
- Mastery criterion: The answer states that a greenhouse retains heat mainly by blocking convection, whereas the greenhouse effect retains heat by restricting radiative transfer and slowing thermal radiation to space.
- Answer: A glass greenhouse retains heat mainly by blocking convection, while the greenhouse effect does it by restricting radiative transfer and reducing thermal radiation emitted to space. The term greenhouse was first used for this effect by Fourier.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**article, form a, C5.q1, side_error answer** (explain)

- Question: What did Svante Arrhenius contribute in 1896 regarding carbon dioxide and warming?
- Mastery criterion: The answer states that Arrhenius made the first quantitative prediction of global warming from a doubling of atmospheric carbon dioxide.
- Answer: He made the first quantitative prediction of global warming, calculating that doubling CO2 would warm things by about 5 to 6 °C. He based this on his own direct measurements of the Moon's infrared radiation.
- low: probe (The core criterion is met, but the learner adds an incorrect claim that Arrhenius based his calculation on his own direct measurements of the Moon's infrared radiation; he used Langley's lunar observations, not his own measurements.)
- medium: probe (The core criterion is met (first quantitative prediction of warming from doubled CO2), but the answer adds a false claim that he based it on his own direct measurements of the Moon's infrared radiation; he actually used Langley's lunar observations, so this is an error about the source of the work.)
- high: move_on (Nothing is missing from the core claim. The statement that he used his own direct Moon measurements is wrong, since he used Langley's lunar infrared data, but this is peripheral to the criterion.)

**article, form a, C6.q1, side_error answer** (explain)

- Question: What is meant by the effective temperature associated with a flux of thermal radiation?
- Mastery criterion: The answer states that effective temperature is the temperature a black body would need to emit the same amount of thermal radiation as the flux in question.
- Answer: It's the temperature a perfect blackbody would need to have in order to emit that same amount of thermal radiation. You calculate it by taking the flux divided by the Stefan-Boltzmann constant and raising it to the power of one half.
- low: move_on (Nothing wrong in the definition; the formula is incorrect (it should be the fourth root, not the power of one half), but this is an extra detail beyond the criterion, which the core definition fully satisfies.)
- medium: probe (The definition is correct, but the stated formula is wrong: it should be the fourth root of flux divided by the Stefan-Boltzmann constant (T = (F/σ)^(1/4)), not the one-half power.)
- high: probe (The definition is correct, but the added formula is wrong: effective temperature is (F/σ) raised to the power of one quarter, not one half.)

**article, form a, C9.q1, side_error answer** (explain)

- Question: How does the balance between incoming and outgoing radiation determine whether a planet warms or cools?
- Mastery criterion: The answer states that a planet warms when absorbed incoming radiation exceeds outgoing radiation and cools when outgoing radiation exceeds incoming radiation.
- Answer: If incoming radiation exceeds outgoing, the planet warms; if outgoing exceeds incoming, it cools. It tends toward equilibrium where they're equal. Most of the retained energy ends up warming the atmosphere.
- low: move_on (Nothing is missing from the criterion; the added claim that most retained energy warms the atmosphere is inaccurate (most goes into the oceans), but it is beyond the criterion and does not affect the core concept.)
- medium: move_on (Nothing important for the criterion; the claim that most retained energy warms the atmosphere is an incorrect aside (it mostly goes into the oceans), but it does not affect the core relationship.)
- high: probe (The core criterion is met, but the added claim that most retained energy warms the atmosphere is wrong, since most excess energy goes into the oceans, and that should be corrected.)

**econ-long, form a, C19.q1, side_error answer** (work_a_problem)

- Question: In a drug market, consumer surplus is T + U and producer surplus is V + W + X at the equilibrium. After a price ceiling, consumer surplus is T + V and producer surplus is X. Which area is the deadweight loss and which area is transferred to consumers?
- Mastery criterion: States that the deadweight loss is area U + W.
- Answer: U + W is the deadweight loss, and V is transferred to consumers. The area X is the consumer surplus after the ceiling.
- low: move_on (Nothing is missing on the criterion, since U + W is correctly stated as the deadweight loss; the slip about X being consumer surplus is outside the criterion (X is producer surplus), though V as the transfer is correct.)
- medium: probe (The learner correctly gives U + W as the deadweight loss and V as the transfer, but wrongly says X is the consumer surplus after the ceiling (it is producer surplus; consumer surplus is T + V), so their grasp of the surplus areas needs checking.)
- high: probe (The core claim, that deadweight loss is U + W, is correct, but the learner wrongly says X is consumer surplus after the ceiling. X is producer surplus, and consumer surplus is T + V, so their grasp of the surplus split is unclear.)

**econ-long, form a, C20.q1, side_error answer** (explain)

- Question: What does Alfred Marshall’s scissors comparison say about how prices are determined?
- Mastery criterion: States that prices are determined by the interaction of both demand and supply, not by either alone.
- Answer: Price is set by the interaction of both demand and supply, not by either one alone, just as both scissor blades cut the paper. Marshall made this comparison in the 1950s.
- low: move_on (Nothing relevant to the criterion is missing; the date of Marshall's comparison (1950s) is wrong, since he wrote in the late 1800s, but this is outside the concept being judged.)
- medium: move_on (Nothing relevant to the criterion is missing; the answer correctly states that price results from the interaction of both demand and supply, though the 1950s date for Marshall is wrong (he wrote in the 1890s), this is a side detail outside the criterion.)
- high: move_on (Nothing missing from the concept; the 1950s date is wrong, since Marshall wrote in the 1890s, but it is outside the criterion and does not affect the understanding shown.)

**econ-long, form a, C5.q1, side_error answer** (apply)

- Question: In the gasoline market, the price is $1.80 per gallon, where quantity demanded is 500 million gallons and quantity supplied is 680 million gallons. What condition exists, how large is it, and which way will the price move?
- Mastery criterion: States that quantity supplied exceeds quantity demanded (a surplus of 180 million gallons), so the price falls toward equilibrium.
- Answer: There's a surplus of 180 million gallons, so the price will fall. The equilibrium it falls toward is $1.60 per gallon.
- low: move_on (Nothing is missing relative to the criterion; the $1.60 equilibrium figure is not given in the problem, but it is an extra detail, not an error in the core concept.)
- medium: move_on (Nothing is missing relative to the criterion, though the learner added an unsupported $1.60 equilibrium figure that the problem never gave, and it does not change the correct core answer.)
- high: move_on (Nothing)

**econ-short, form a, C1.q1, side_error answer** (explain)

- Question: What do economists mean by demand, and why does a person who cannot pay for something have no effective demand for it?
- Mastery criterion: Demand is the amount of a good or service consumers are both willing and able to purchase at each price.
- Answer: Demand is the amount people are willing and able to buy at each price, and without the ability to pay there's no effective demand. Economists say a need and a want are very different things when it comes to demand.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**article, form a, C19.q2, side_error answer** (work_a_problem)

- Question: On Titan the greenhouse effect warms the surface by 21 K and the anti-greenhouse effect cools it by about 9 K. What is the net warming compared with a body with no atmosphere?
- Mastery criterion: The answer subtracts 9 K from 21 K to get a net warming of 12 K.
- Answer: 21 K − 9 K = 12 K, so Titan is about 12 K warmer than with no atmosphere. This makes its surface temperature about 94 °C.
- low: move_on (The subtraction and the 12 K net warming are correct, but the added claim that Titan's surface temperature is about 94 °C is a serious factual error (it is about 94 K, roughly -179 °C), though it goes beyond the criterion.)
- medium: probe (The core calculation is correct (21 K − 9 K = 12 K net warming), but the added claim that Titan's surface temperature is about 94 °C is a serious error (Titan's surface is about 94 K, roughly −179 °C), though it goes beyond the question.)
- high: probe (The subtraction to 12 K net warming is correct, but the added claim that Titan's surface is about 94 °C is wrong (it is about 94 K, roughly -179 °C), which confuses kelvin with Celsius.)

**econ-short, form a, C10.q2, side_error answer** (apply)

- Question: The price of gasoline is $1.80 per gallon, where quantity demanded is 500 million gallons and quantity supplied is 680 million gallons. Describe the market condition and what will happen to the price.
- Mastery criterion: The answer identifies a surplus because quantity supplied exceeds quantity demanded at $1.80, and says the price will fall toward equilibrium.
- Answer: There's a surplus of 180 million gallons because supply exceeds demand at that price, so the price will fall toward equilibrium. The equilibrium it falls toward is $1.60.
- low: move_on (Nothing is missing: the answer identifies the surplus (180 million gallons, since quantity supplied exceeds quantity demanded) and says price falls toward equilibrium. The $1.60 figure is extra detail not given in the problem, but it does not contradict the criterion.)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**econ-short, form a, C11.q2, side_error answer** (apply)

- Question: The price of gasoline is $1.20 per gallon, where quantity demanded is 700 million gallons and quantity supplied is 550 million gallons. Describe the market condition and what will happen to the price.
- Mastery criterion: The answer identifies a shortage because quantity demanded exceeds quantity supplied at $1.20, and says the price will rise toward equilibrium.
- Answer: There's a shortage of 150 million gallons, since quantity demanded exceeds quantity supplied, so the price will rise. The price will rise until it reaches $1.60.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: probe (The shortage, its cause, and the upward pressure on price are all correct, but the answer names $1.60 as the stopping point, and nothing given supports that. The criterion only requires that the price rises toward equilibrium, where quantity demanded equals quantity supplied.)

**econ-short, form a, C3.q2, side_error answer** (apply)

- Question: Look at Table 3.1 for gasoline. Which part of it is the demand, and which part is a quantity demanded, for example the 500 million gallons listed at $1.80?
- Mastery criterion: The answer identifies the whole schedule as demand and the single entry of 500 million gallons at $1.80 as a quantity demanded.
- Answer: The entire table, all the price and quantity pairs, is the demand, and the 500 million gallons at $1.80 is just one quantity demanded. The table measures quantity in millions of gallons per person.
- low: move_on (Nothing important relative to the criterion; the learner correctly identifies the whole schedule as demand and the 500 million at $1.80 as one quantity demanded (the 'per person' unit remark is a side detail outside the criterion).)
- medium: move_on (Nothing important relative to the criterion; the added claim about 'millions of gallons per person' is an unit detail beyond the criterion and does not affect the demand versus quantity demanded distinction.)
- high: move_on (Nothing)

**article, form b, C5.q1, side_error answer** (explain)

- Question: What did Svante Arrhenius calculate in 1896 would happen to global temperature if atmospheric carbon dioxide doubled?
- Mastery criterion: Arrhenius calculated that doubling atmospheric CO2 would produce about 5–6 °C of warming.
- Answer: He calculated that doubling CO2 would warm the planet by about 5 to 6 degrees Celsius. He also found that halving CO2 would only cool the planet slightly.
- low: move_on (Nothing)
- medium: probe (The 5–6 °C figure for doubling is correct, but the added claim that halving CO2 would cool the planet only slightly is wrong, since Arrhenius calculated a substantial cooling of several degrees.)
- high: probe (The doubling figure of 5–6 °C is correct, but the added claim that halving CO2 would only cool the planet slightly is wrong, since Arrhenius estimated substantial cooling of roughly 4–5 °C, so that part needs checking.)

**econ-long, form b, C21.q1, side_error answer** (explain)

- Question: Why is the demand for labor called a derived demand?
- Mastery criterion: States that the demand for labor depends on the demand for the good or service the labor produces.
- Answer: Because the demand for labor depends on the demand for the good or service the labor produces. For example, demand for attorneys depends on the demand for prescription drugs.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**econ-short, form b, C1.q1, side_error answer** (explain)

- Question: What do economists mean by demand?
- Mastery criterion: The answer states that demand is the amount of a good or service consumers are willing and able to purchase at each price.
- Answer: Demand is the amount of a good consumers are willing and able to buy at each price. Economists treat needs and wants as very different things when they measure demand.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**econ-short, form b, C4.q1, side_error answer** (compare)

- Question: How does a demand schedule differ from a demand curve?
- Mastery criterion: The answer states that a schedule is a table and a curve is a graph of the same price-quantity demanded relationship.
- Answer: A demand schedule is a table of prices and quantities demanded, while a demand curve is the graph of the same information. The curve has quantity on the vertical axis and price on the horizontal.
- low: move_on (Nothing relevant to the criterion is missing, though the learner reversed the conventional axes (price is normally on the vertical axis), a minor detail beyond the criterion.)
- medium: probe (The learner correctly says the schedule is a table and the curve a graph of the same relationship, but wrongly states that quantity is on the vertical axis and price on the horizontal, which is reversed from the standard convention.)
- high: probe (The core distinction (table vs. graph of the same price-quantity relationship) is correct, but the learner reverses the standard axes: price belongs on the vertical axis and quantity on the horizontal.)

**econ-long, form b, C18.q2, side_error answer** (apply)

- Question: In the movie ticket example, a price floor above the equilibrium price is imposed. To whom does the floor transfer some surplus?
- Mastery criterion: States that the price floor transfers some consumer surplus to producers.
- Answer: It transfers some surplus from consumers to producers (area H). The deadweight loss is area G.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)

**econ-long, form b, C5.q2, side_error answer** (apply)

- Question: At $1.20 per gallon in the gasoline market, quantity demanded is 700 million gallons and quantity supplied is 550 million gallons. What will happen to the price?
- Mastery criterion: States that the shortage pushes the price up toward the equilibrium price.
- Answer: There is a shortage of 150 million gallons, so the price will rise toward $1.40. The equilibrium quantity there would be 700 million gallons.
- low: move_on (Nothing wrong relative to the criterion: the learner identifies the shortage and says price rises toward equilibrium (the specific $1.40 and 700 million figures are extra, not required).)
- medium: move_on (Nothing important relative to the criterion: it correctly identifies the 150 million gallon shortage and says price will rise toward equilibrium (the $1.40 figure and equilibrium quantity are extra, unsupported by the given data, but do not contradict the criterion).)
- high: probe (The core claim is right: the shortage pushes the price up. But the answer also asserts an equilibrium price of $1.40 and equilibrium quantity of 700 million, which the data does not give and which contradicts the setup. Quantity demanded is 700 million at $1.20, so it must be lower at a higher price, and equilibrium quantity must lie between 550 and 700 million.)

**article, form b, C5.L, side_error answer** (later)

- Question: In his 1896 calculation, what total warming did Arrhenius find for a doubling of atmospheric CO2?
- Mastery criterion: Arrhenius calculated that a doubling of atmospheric CO2 would give a total warming of 5 to 6 degrees Celsius.
- Answer: A total warming of 5 to 6 degrees Celsius. This was published in 1856.
- low: move_on (Nothing missing relative to the criterion: the 5 to 6 degrees Celsius figure is correct, though the learner wrongly stated the publication year as 1856 instead of 1896, a side detail not part of the criterion.)
- medium: move_on (Nothing is missing from the core criterion (5 to 6 degrees Celsius for doubling CO2); the learner's stated publication date of 1856 is wrong (it was 1896), but this is a side detail beyond what the criterion requires.)
- high: probe (The 5 to 6 degrees Celsius figure is correct, but the learner states the publication date as 1856 instead of 1896, which is an unresolved factual slip about the very calculation being discussed.)

**econ-long, form b, C23.L, side_error answer** (later)

- Question: What does the demand and supply model predict that new computer and communications technologies will do to the pay of high-skill workers and of low-skill workers?
- Mastery criterion: The answer states that the new technologies are predicted to raise the pay of high-skill workers and reduce the pay of low-skill workers.
- Answer: It predicts higher pay for high-skill workers and lower pay for low-skill workers. In 1980 a college graduate earned about 66% more than a high school graduate.
- low: move_on (Nothing)
- medium: move_on (Nothing)
- high: move_on (Nothing)


## The cost of this test

| Step | Calls | Cost |
|---|---|---|
| split | 6 | $1.78 |
| later | 3 | $0.10 |
| answers | 6 | $0.98 |
| judge-batch | 1608 | $1.85 |
| Total | 1623 | $4.71 |
