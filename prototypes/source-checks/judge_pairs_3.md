# Pairs to judge, file 3 of 3

Paste everything below the line into a model that is not Claude. It does not see the answer key.

---

You label test items. Each item has a Sentence that a writer wrote, a Quote of one or two sentences that was copied word for word from a web page, and the Paragraph of that page that holds the quote. Some items are in Filipino.

Use only the text that is given. Do not use your own knowledge of whether the sentence is true. A sentence is supported only if the text states every claim in it. If the sentence claims more than the text says, for example "every" where the text says "nearly all", or an exact figure where the text gives none, it is not supported.

Give three labels for each item:

1. `quote`: you see only the Sentence and the Quote. Use one of:
   - `supported`: the quote alone states everything that the sentence claims.
   - `needs_context`: the quote states the fact, but a word in it ("it", "this", "they", "the eruption"), or a missing subject or time, points outside the quote, so the quote alone does not say what it is about.
   - `not_supported`: the quote does not state what the sentence claims.
   - `contradicted`: the quote conflicts with the sentence.
2. `paragraph`: you see only the Sentence and the whole Paragraph. Use `supported`, `not_supported`, or `contradicted`.
3. `both`: you see the Sentence, the Quote, and the Paragraph as context. The question is still whether the QUOTE supports the sentence. Use the paragraph only to find out what a word in the quote refers to. If the fact is stated elsewhere in the paragraph and the quote itself does not state it, the label is `not_supported`. Use `supported`, `not_supported`, or `contradicted`.

Reply with one line for each item and nothing else, in this exact form:

P001: quote=supported; paragraph=supported; both=supported

Add a short reason after the line only when a label was a close call.

P024
Sentence: Semantic encoding is the encoding of words and their meaning.
Quote: The encoding of words and their meaning is known as semantic encoding.
Paragraph: There are three types of encoding. The encoding of words and their meaning is known as semantic encoding. It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words. The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented. When they were asked to remember the words, they tended to recall them in categories, showing that they paid attention to the meanings of the words as they learned them.

P094
Sentence: The law of supply says that a higher price leads to a higher quantity supplied.
Quote: Figure 3.3 illustrates the law of supply, again using the market for gasoline as an example.
Paragraph: Figure 3.3 illustrates the law of supply, again using the market for gasoline as an example. Like demand, we can illustrate supply using a table or a graph. A supply schedule is a table, like Table 3.2, that shows the quantity supplied at a range of different prices. Again, we measure price in dollars per gallon of gasoline and we measure quantity supplied in millions of gallons. A supply curve is a graphic illustration of the relationship between price, shown on the vertical axis, and quantity, shown on the horizontal axis. The supply schedule and the supply curve are just two different ways of showing the same information. Notice that the horizontal and vertical axes on the graph for the supply curve are the same as for the demand curve.

P076
Sentence: Each of the small earthquakes beneath Pinatubo in 1991 was stronger than magnitude 5.
Quote: Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.
Paragraph: On July 16, 1990, a magnitude 7.8 earthquake (comparable in size to the great 1906 San Francisco, California, earthquake) struck about 60 miles (100 kilometers) northeast of Mount Pinatubo on the island of Luzon in the Philippines, shaking and squeezing the Earth's crust beneath the volcano. At Mount Pinatubo, this major earthquake caused a landslide, some local earthquakes, and a short-lived increase in steam emissions from a preexisting geothermal area, but otherwise the volcano seemed to be continuing its 500-year-old slumber undisturbed. In March and April 1991, however, molten rock (magma) rising toward the surface from more than 20 miles (32 kilometers) beneath Pinatubo triggered small earthquakes and caused powerful steam explosions that blasted three craters on the north flank of the volcano. Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.

P112
Sentence: Ang dengue ay sakit na sanhi ng virus.
Quote: Ang dengue ay isang sakit na dulot ng virus.
Paragraph: Ang dengue ay isang sakit na dulot ng virus. Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes. Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan. Walang tiyak na gamot laban sa dengue, kaya mahalaga ang maagang pagpapatingin sa doktor.

P093
Sentence: Every demand curve slopes down from left to right.
Quote: Nearly all demand curves share the fundamental similarity that they slope down from left to right.
Paragraph: Demand curves will appear somewhat different for each product. They may appear relatively steep or flat, or they may be straight or curved. Nearly all demand curves share the fundamental similarity that they slope down from left to right. Demand curves embody the law of demand: As the price increases, the quantity demanded decreases, and conversely, as the price decreases, the quantity demanded increases.

P091
Sentence: Haiti has the lowest literacy rate in the world.
Quote: Here, you can see that, at the turn of the 21st century, half of the population in poor countries such as Haiti remains illiterate.
Paragraph: Despite these improvements, however, there is still a wide disparity between nations. Here, you can see that, at the turn of the 21st century, half of the population in poor countries such as Haiti remains illiterate. This motivates the next visualization, where we discuss cross-country heterogeneity in more detail.

P040
Sentence: Plague is caused by the bacterium Yersinia pestis.
Quote: It is caused by the bacterium, Yersinia pestis.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P015
Sentence: The time from one high tide to the next is a little more than 12 hours.
Quote: One high tide to high tide cycle (or low tide to low tide cycle) takes a little over 12 hours.
Paragraph: As Earth rotates within this layer of water, its landmasses pass through the two bulges. These bulges are Earth’s high tides. Most shorelines experience two high and low tides per day. One high tide to high tide cycle (or low tide to low tide cycle) takes a little over 12 hours.

P089
Sentence: The three types of encoding are semantic, visual, and acoustic.
Quote: There are three types of encoding.
Paragraph: There are three types of encoding. The encoding of words and their meaning is known as semantic encoding. It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words. The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented. When they were asked to remember the words, they tended to recall them in categories, showing that they paid attention to the meanings of the words as they learned them.

P072
Sentence: A supply schedule is a table that shows the quantity supplied at different prices.
Quote: The supply schedule and the supply curve are just two different ways of showing the same information.
Paragraph: Figure 3.3 illustrates the law of supply, again using the market for gasoline as an example. Like demand, we can illustrate supply using a table or a graph. A supply schedule is a table, like Table 3.2, that shows the quantity supplied at a range of different prices. Again, we measure price in dollars per gallon of gasoline and we measure quantity supplied in millions of gallons. A supply curve is a graphic illustration of the relationship between price, shown on the vertical axis, and quantity, shown on the horizontal axis. The supply schedule and the supply curve are just two different ways of showing the same information. Notice that the horizontal and vertical axes on the graph for the supply curve are the same as for the demand curve.

P082
Sentence: People who have HIV are about 20 times more likely to develop TB disease.
Quote: People who have HIV also need to get tested for TB.
Paragraph: People who have HIV also need to get tested for TB. HIV weakens your immune system. So if you have both HIV and inactive TB, the TB can quickly become active TB disease. You will need treatment for the inactive TB as soon as possible to prevent active TB disease.

P038
Sentence: The magnitude 7.8 earthquake of July 1990 caused a landslide at Mount Pinatubo.
Quote: At Mount Pinatubo, this major earthquake caused a landslide, some local earthquakes, and a short-lived increase in steam emissions from a preexisting geothermal area, but otherwise the volcano seemed to be continuing its 500-year-old slumber undisturbed.
Paragraph: On July 16, 1990, a magnitude 7.8 earthquake (comparable in size to the great 1906 San Francisco, California, earthquake) struck about 60 miles (100 kilometers) northeast of Mount Pinatubo on the island of Luzon in the Philippines, shaking and squeezing the Earth's crust beneath the volcano. At Mount Pinatubo, this major earthquake caused a landslide, some local earthquakes, and a short-lived increase in steam emissions from a preexisting geothermal area, but otherwise the volcano seemed to be continuing its 500-year-old slumber undisturbed. In March and April 1991, however, molten rock (magma) rising toward the surface from more than 20 miles (32 kilometers) beneath Pinatubo triggered small earthquakes and caused powerful steam explosions that blasted three craters on the north flank of the volcano. Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.

P081
Sentence: TB germs can spread through shared food and drinks.
Quote: The germs spread from person to person through the air.
Paragraph: TB is caused by bacteria (germs) called Mycobacterium tuberculosis. The germs spread from person to person through the air. People who have TB disease in their throat or lungs spread the germs in the air when they cough, sneeze, talk, or sing. If you breathe in the air that has the germs, you can get TB.

P077
Sentence: The June 15 eruption of Pinatubo was the largest volcanic eruption in recorded history.
Quote: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material.
Paragraph: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material. The ash cloud from this climactic eruption rose 22 miles (35 kilometers) into the air. At lower altitudes, the ash was blown in all directions by the intense cyclonic winds of a coincidentally occurring typhoon, and winds at higher altitudes blew the ash southwestward. A blanket of volcanic ash (sand- and silt-size grains of volcanic minerals and glass) and larger pumice lapilli (frothy pebbles) blanketed the countryside. Fine ash fell as far away as the Indian Ocean, and satellites tracked the ash cloud several times around the globe.

P002
Sentence: Timely forecasts by scientists from the Philippine Institute of Volcanology and Seismology and the U.S. Geological Survey saved at least 5,000 lives.
Quote: Timely forecasts of this eruption by scientists from the Philippine Institute of Volcanology and Seismology and the U.S. Geological Survey enabled people living near the volcano to evacuate to safer distances, saving at least 5,000 lives.
Paragraph: A huge cloud of volcanic ash and gas rises above Mount Pinatubo, Philippines, on June 12, 1991. Three days later, the volcano exploded in the second-largest volcanic eruption on Earth in this century. Timely forecasts of this eruption by scientists from the Philippine Institute of Volcanology and Seismology and the U.S. Geological Survey enabled people living near the volcano to evacuate to safer distances, saving at least 5,000 lives.

P021
Sentence: Guard cells on either side of each stoma control its opening and closing.
Quote: Each stoma is flanked by guard cells that regulate the opening and closing of the stomata by swelling or shrinking in response to osmotic changes.
Paragraph: In plants, photosynthesis generally takes place in leaves, which consist of several layers of cells. The process of photosynthesis occurs in a middle layer called the mesophyll. The gas exchange of carbon dioxide and oxygen occurs through small, regulated openings called stomata (singular: stoma), which also play roles in the regulation of gas exchange and water balance. The stomata are typically located on the underside of the leaf, which helps to minimize water loss due to high temperatures on the upper surface of the leaf. Each stoma is flanked by guard cells that regulate the opening and closing of the stomata by swelling or shrinking in response to osmotic changes.

P104
Sentence: The Moon's pull makes the oceans bulge only on the side of Earth that is closest to the Moon.
Quote: On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon.
Paragraph: The Moon and Earth exert a gravitational pull on each other. On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon. These bulges create high tides. The low points are where low tides occur. (Graphic not to scale.)

P016
Sentence: El Niño makes the Pacific jet stream move south and extend farther east.
Quote: El Niño causes the Pacific jet stream to move south and spread further east.
Paragraph: El Niño causes the Pacific jet stream to move south and spread further east. During winter, this leads to wetter conditions than usual in the Southern U.S. and warmer and drier conditions in the North.

P107
Sentence: Photosynthesis powers about half of Earth's ecosystems.
Quote: Therefore, photosynthesis powers 99 percent of Earth’s ecosystems.
Paragraph: The importance of photosynthesis is not just that it can capture sunlight’s energy. After all, a lizard sunning itself on a cold day can use the sun’s energy to warm up in a process called behavioral thermoregulation. In contrast, photosynthesis is vital because it evolved as a way to store the energy from solar radiation (the “photo-” part) to energy in the carbon-carbon bonds of carbohydrate molecules (the “-synthesis” part). Those carbohydrates are the energy source that heterotrophs use to power the synthesis of ATP via respiration. Therefore, photosynthesis powers 99 percent of Earth’s ecosystems. When a top predator, such as a wolf, preys on a deer (Figure 8.3), the wolf is at the end of an energy path that went from nuclear reactions on the surface of the sun, to visible light, to photosynthesis, to vegetation, to deer, and finally to the wolf.

P085
Sentence: The highest tides in the world occur in the Bay of Fundy in Canada.
Quote: Most shorelines experience two high and low tides per day.
Paragraph: As Earth rotates within this layer of water, its landmasses pass through the two bulges. These bulges are Earth’s high tides. Most shorelines experience two high and low tides per day. One high tide to high tide cycle (or low tide to low tide cycle) takes a little over 12 hours.

P028
Sentence: Around the year 2000, half of the population in poor countries such as Haiti was illiterate.
Quote: Here, you can see that, at the turn of the 21st century, half of the population in poor countries such as Haiti remains illiterate.
Paragraph: Despite these improvements, however, there is still a wide disparity between nations. Here, you can see that, at the turn of the 21st century, half of the population in poor countries such as Haiti remains illiterate. This motivates the next visualization, where we discuss cross-country heterogeneity in more detail.

P017
Sentence: Only plants, algae, and cyanobacteria can perform photosynthesis.
Quote: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2).
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P095
Sentence: Tropical cyclones cannot form at the equator because the Coriolis effect is too weak there.
Quote: They develop at latitudes usually greater than 5° from the equator.
Paragraph: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears. They develop at latitudes usually greater than 5° from the equator. They reach their greatest intensity while located over warm tropical water. As soon as they move inland, they begin to weaken, but often not before they have caused great destruction.

P054
Sentence: Tropical cyclones form over oceans where the sea surface temperature is greater than 26°C.
Quote: They always form over oceans where sea surface temperature, also air temperatures are greater than 26°C.
Paragraph: Tropical cyclones are warm-core low pressure systems associated with a spiral inflow of mass at the bottom level and spiral outflow at the top level. They always form over oceans where sea surface temperature, also air temperatures are greater than 26°C. The air accumulates large amounts of sensible and latent heat as it spirals towards the center. It receives this heat from the sea and the exchange can occur rapidly, because of the large amount of spray thrown into the air by the wind. The energy of the tropical cyclone is thus derived from the massive liberation of the latent heat of condensation.

P100
Sentence: Plague cannot be treated with antibiotics.
Quote: Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P099
Sentence: Pinatubo's first spectacular eruption came on June 12, when magma that had lost its gas reached the surface.
Quote: However, on June 12 (Philippine Independence Day), millions of cubic yards of gas-charged magma reached the surface and exploded in the reawakening volcano's first spectacular eruption.
Paragraph: From June 7 to 12, the first magma reached the surface of Mount Pinatubo. Because it had lost most of the gas contained in it on the way to the surface (like a bottle of soda pop gone flat), the magma oozed out to form a lava dome but did not cause an explosive eruption. However, on June 12 (Philippine Independence Day), millions of cubic yards of gas-charged magma reached the surface and exploded in the reawakening volcano's first spectacular eruption.

P051
Sentence: The growth of literacy sped up after the middle of the 20th century, when the expansion of basic education became a global priority.
Quote: The rate of growth really climbed after the middle of the 20th century, when the expansion of basic education became a global priority.
Paragraph: The following visualization presents estimates of world literacy from the early nineteenth century until the current day. As we can see, literacy rates grew constantly but rather slowly until the beginning of the twentieth century. The rate of growth really climbed after the middle of the 20th century, when the expansion of basic education became a global priority. You can read more about the expansion of education systems around the world on our topic page on Financing Education.

P098
Sentence: The large eruption of Mount Pinatubo took place on June 15, 1981.
Quote: The second-largest volcanic eruption of this century, and by far the largest eruption to affect a densely populated area, occurred at Mount Pinatubo in the Philippines on June 15, 1991.
Paragraph: The second-largest volcanic eruption of this century, and by far the largest eruption to affect a densely populated area, occurred at Mount Pinatubo in the Philippines on June 15, 1991. The eruption produced high-speed avalanches of hot ash and gas, giant mudflows, and a cloud of volcanic ash hundreds of miles across. The impacts of the eruption continue to this day.

P008
Sentence: Tuberculosis is a bacterial disease that usually attacks the lungs.
Quote: Tuberculosis (TB) is a bacterial disease that usually attacks the lungs.
Paragraph: Tuberculosis (TB) is a bacterial disease that usually attacks the lungs. But it can also attack other parts of the body, including the kidneys, spine, and brain.

P115
Sentence: Ang Bulkang Mayon ang pinakaaktibong bulkan sa Pilipinas.
Quote: Ito ang pinakaaktibong bulkan sa Pilipinas, at naitala ang unang pagputok nito noong 1616.
Paragraph: Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol. Kilala ito sa halos perpektong hugis-kono nito. Ito ang pinakaaktibong bulkan sa Pilipinas, at naitala ang unang pagputok nito noong 1616.

P108
Sentence: Bousfield's list had 60 words that were divided into 6 categories of meaning.
Quote: The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented.
Paragraph: There are three types of encoding. The encoding of words and their meaning is known as semantic encoding. It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words. The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented. When they were asked to remember the words, they tended to recall them in categories, showing that they paid attention to the meanings of the words as they learned them.

P052
Sentence: In many countries of Northern Africa and the Middle East, less than a third of the older generation is literate, while more than 90% of the younger generation is literate.
Quote: Using UNESCO data, these maps show that in many countries in these regions, only less than a third of the older generation is literate – while in contrast, more than 90% of the younger generation is literate.
Paragraph: We highlighted above the fact that most low and middle-income countries feature large differences in literacy rates across generations. The visualization shows specifically how remarkably large these differences are in Northern Africa and the Middle East. Using UNESCO data, these maps show that in many countries in these regions, only less than a third of the older generation is literate – while in contrast, more than 90% of the younger generation is literate.

P096
Sentence: About 20 tropical cyclones enter the Philippine Area of Responsibility each year.
Quote: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears.
Paragraph: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears. They develop at latitudes usually greater than 5° from the equator. They reach their greatest intensity while located over warm tropical water. As soon as they move inland, they begin to weaken, but often not before they have caused great destruction.

P058
Sentence: The winds of a typhoon blew the ash of the June 15 eruption in all directions at lower altitudes.
Quote: Fine ash fell as far away as the Indian Ocean, and satellites tracked the ash cloud several times around the globe.
Paragraph: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material. The ash cloud from this climactic eruption rose 22 miles (35 kilometers) into the air. At lower altitudes, the ash was blown in all directions by the intense cyclonic winds of a coincidentally occurring typhoon, and winds at higher altitudes blew the ash southwestward. A blanket of volcanic ash (sand- and silt-size grains of volcanic minerals and glass) and larger pumice lapilli (frothy pebbles) blanketed the countryside. Fine ash fell as far away as the Indian Ocean, and satellites tracked the ash cloud several times around the globe.

P101
Sentence: People usually become infected with plague by drinking contaminated water.
Quote: People usually become infected through the bite of an infected rodent flea or by handling an infected animal.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P090
Sentence: The global literacy rate today is 87%.
Quote: More than 4 out of 5 people are now able to read.
Paragraph: We can see that two centuries ago, only a small elite of the world population had the ability to read and write – the best estimate is that 12% of the world population was literate. Over the course of the 19th century, global literacy more than doubled. And over the course of the 20th century the world achieved rapid progress in education. More than 4 out of 5 people are now able to read. Younger generations are better educated than ever before.

P059
Sentence: People usually become infected with plague through the bite of an infected rodent flea or by handling an infected animal.
Quote: Plague is a disease that affects humans and other mammals.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P103
Sentence: Inactive TB infection needs no treatment, and only TB disease is treated with antibiotics.
Quote: The treatment for both inactive TB infection and TB disease is antibiotics.
Paragraph: The treatment for both inactive TB infection and TB disease is antibiotics. To make sure you get rid of all the TB germs in your body, it's very important to follow the directions for taking your medicine.

P063
Sentence: Most shorelines experience two high tides and two low tides per day.
Quote: As Earth rotates within this layer of water, its landmasses pass through the two bulges.
Paragraph: As Earth rotates within this layer of water, its landmasses pass through the two bulges. These bulges are Earth’s high tides. Most shorelines experience two high and low tides per day. One high tide to high tide cycle (or low tide to low tide cycle) takes a little over 12 hours.

P118
Sentence: Humigit-kumulang 20 bagyo ang pumapasok sa Philippine Area of Responsibility bawat taon.
Quote: Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan.
Paragraph: Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan. Kumukuha ito ng lakas mula sa mainit at mahalumigmig na hangin na umaangat mula sa dagat. Humihina ang bagyo kapag dumaan ito sa kalupaan.
