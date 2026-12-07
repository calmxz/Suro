# Pairs to judge, file 1 of 3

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

P117
Sentence: Mas madalas kumagat ang lamok na Aedes tuwing umaga at dapit-hapon.
Quote: Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes.
Paragraph: Ang dengue ay isang sakit na dulot ng virus. Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes. Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan. Walang tiyak na gamot laban sa dengue, kaya mahalaga ang maagang pagpapatingin sa doktor.

P113
Sentence: Nabubuo ang bagyo sa ibabaw ng mainit na karagatan.
Quote: Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan.
Paragraph: Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan. Kumukuha ito ng lakas mula sa mainit at mahalumigmig na hangin na umaangat mula sa dagat. Humihina ang bagyo kapag dumaan ito sa kalupaan.

P011
Sentence: In a person who has both HIV and inactive TB, the TB can quickly become active TB disease.
Quote: So if you have both HIV and inactive TB, the TB can quickly become active TB disease.
Paragraph: People who have HIV also need to get tested for TB. HIV weakens your immune system. So if you have both HIV and inactive TB, the TB can quickly become active TB disease. You will need treatment for the inactive TB as soon as possible to prevent active TB disease.

P014
Sentence: Most shorelines have two high tides and two low tides each day.
Quote: Most shorelines experience two high and low tides per day.
Paragraph: As Earth rotates within this layer of water, its landmasses pass through the two bulges. These bulges are Earth’s high tides. Most shorelines experience two high and low tides per day. One high tide to high tide cycle (or low tide to low tide cycle) takes a little over 12 hours.

P004
Sentence: Lahars, which are giant mudflows of volcanic material, have caused more destruction than the eruption itself.
Quote: Ash deposits from the eruption have also been remobilized by monsoon and typhoon rains to form giant mudflows of volcanic materials (lahars), which have caused more destruction than the eruption itself (photo at right shows village buried by lahars).
Paragraph: Following Mount Pinatubo's cataclysmic June 15, 1991, eruption, thousands of roofs collapsed under the weight of ash made wet by heavy rains (see example in photo above). Ash deposits from the eruption have also been remobilized by monsoon and typhoon rains to form giant mudflows of volcanic materials (lahars), which have caused more destruction than the eruption itself (photo at right shows village buried by lahars). (Photo above courtesy of Peter Baxter, University of Cambridge.

P027
Sentence: Global literacy more than doubled during the 19th century.
Quote: Over the course of the 19th century, global literacy more than doubled.
Paragraph: We can see that two centuries ago, only a small elite of the world population had the ability to read and write – the best estimate is that 12% of the world population was literate. Over the course of the 19th century, global literacy more than doubled. And over the course of the 20th century the world achieved rapid progress in education. More than 4 out of 5 people are now able to read. Younger generations are better educated than ever before.

P060
Sentence: TB is caused by bacteria called Mycobacterium tuberculosis.
Quote: If you breathe in the air that has the germs, you can get TB.
Paragraph: TB is caused by bacteria (germs) called Mycobacterium tuberculosis. The germs spread from person to person through the air. People who have TB disease in their throat or lungs spread the germs in the air when they cough, sneeze, talk, or sing. If you breathe in the air that has the germs, you can get TB.

P079
Sentence: A vaccine against plague is widely available to the public.
Quote: Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P013
Sentence: The Moon's gravity makes Earth's oceans bulge on the side nearest the Moon and on the side farthest from it.
Quote: On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon.
Paragraph: The Moon and Earth exert a gravitational pull on each other. On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon. These bulges create high tides. The low points are where low tides occur. (Graphic not to scale.)

P001
Sentence: Mount Pinatubo in the Philippines erupted on June 15, 1991.
Quote: The second-largest volcanic eruption of this century, and by far the largest eruption to affect a densely populated area, occurred at Mount Pinatubo in the Philippines on June 15, 1991.
Paragraph: The second-largest volcanic eruption of this century, and by far the largest eruption to affect a densely populated area, occurred at Mount Pinatubo in the Philippines on June 15, 1991. The eruption produced high-speed avalanches of hot ash and gas, giant mudflows, and a cloud of volcanic ash hundreds of miles across. The impacts of the eruption continue to this day.

P114
Sentence: Humihina ang bagyo kapag tumawid ito sa lupa.
Quote: Humihina ang bagyo kapag dumaan ito sa kalupaan.
Paragraph: Ang bagyo ay nabubuo sa ibabaw ng mainit na karagatan. Kumukuha ito ng lakas mula sa mainit at mahalumigmig na hangin na umaangat mula sa dagat. Humihina ang bagyo kapag dumaan ito sa kalupaan.

P120
Sentence: Ang dengue ay sakit na dulot ng bakterya.
Quote: Ang dengue ay isang sakit na dulot ng virus.
Paragraph: Ang dengue ay isang sakit na dulot ng virus. Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes. Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan. Walang tiyak na gamot laban sa dengue, kaya mahalaga ang maagang pagpapatingin sa doktor.

P109
Sentence: According to the law of demand, the quantity demanded rises when the price rises.
Quote: Demand curves embody the law of demand: As the price increases, the quantity demanded decreases, and conversely, as the price decreases, the quantity demanded increases.
Paragraph: Demand curves will appear somewhat different for each product. They may appear relatively steep or flat, or they may be straight or curved. Nearly all demand curves share the fundamental similarity that they slope down from left to right. Demand curves embody the law of demand: As the price increases, the quantity demanded decreases, and conversely, as the price decreases, the quantity demanded increases.

P033
Sentence: Tropical cyclones are warm-core low pressure systems.
Quote: Tropical cyclones are warm-core low pressure systems associated with a spiral inflow of mass at the bottom level and spiral outflow at the top level.
Paragraph: Tropical cyclones are warm-core low pressure systems associated with a spiral inflow of mass at the bottom level and spiral outflow at the top level. They always form over oceans where sea surface temperature, also air temperatures are greater than 26°C. The air accumulates large amounts of sensible and latent heat as it spirals towards the center. It receives this heat from the sea and the exchange can occur rapidly, because of the large amount of spray thrown into the air by the wind. The energy of the tropical cyclone is thus derived from the massive liberation of the latent heat of condensation.

P061
Sentence: HIV weakens the immune system, so inactive TB can quickly become active TB disease.
Quote: People who have HIV also need to get tested for TB.
Paragraph: People who have HIV also need to get tested for TB. HIV weakens your immune system. So if you have both HIV and inactive TB, the TB can quickly become active TB disease. You will need treatment for the inactive TB as soon as possible to prevent active TB disease.

P012
Sentence: Both inactive TB infection and TB disease are treated with antibiotics.
Quote: The treatment for both inactive TB infection and TB disease is antibiotics.
Paragraph: The treatment for both inactive TB infection and TB disease is antibiotics. To make sure you get rid of all the TB germs in your body, it's very important to follow the directions for taking your medicine.

P064
Sentence: La Niña pushes the jet stream northward.
Quote: The North and Canada tend to be wetter and colder.
Paragraph: La Niña causes the jet stream to move northward and to weaken over the eastern Pacific. During La Niña winters, the South sees warmer and drier conditions than usual. The North and Canada tend to be wetter and colder.

P075
Sentence: The 1991 eruption of Mount Pinatubo lowered global temperatures by about half a degree Celsius.
Quote: Three days later, the volcano exploded in the second-largest volcanic eruption on Earth in this century.
Paragraph: A huge cloud of volcanic ash and gas rises above Mount Pinatubo, Philippines, on June 12, 1991. Three days later, the volcano exploded in the second-largest volcanic eruption on Earth in this century. Timely forecasts of this eruption by scientists from the Philippine Institute of Volcanology and Seismology and the U.S. Geological Survey enabled people living near the volcano to evacuate to safer distances, saving at least 5,000 lives.

P111
Sentence: Ang Bulkang Mayon ay nasa lalawigan ng Albay.
Quote: Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol.
Paragraph: Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol. Kilala ito sa halos perpektong hugis-kono nito. Ito ang pinakaaktibong bulkan sa Pilipinas, at naitala ang unang pagputok nito noong 1616.

P006
Sentence: Antibiotics can cure plague, but they must be given promptly.
Quote: Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P026
Sentence: More than four out of five people can now read.
Quote: More than 4 out of 5 people are now able to read.
Paragraph: We can see that two centuries ago, only a small elite of the world population had the ability to read and write – the best estimate is that 12% of the world population was literate. Over the course of the 19th century, global literacy more than doubled. And over the course of the 20th century the world achieved rapid progress in education. More than 4 out of 5 people are now able to read. Younger generations are better educated than ever before.

P041
Sentence: People usually get plague from the bite of an infected rodent flea or from handling an infected animal.
Quote: People usually become infected through the bite of an infected rodent flea or by handling an infected animal.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P088
Sentence: In most plants, the stomata open during the day and close at night.
Quote: The gas exchange of carbon dioxide and oxygen occurs through small, regulated openings called stomata (singular: stoma), which also play roles in the regulation of gas exchange and water balance.
Paragraph: In plants, photosynthesis generally takes place in leaves, which consist of several layers of cells. The process of photosynthesis occurs in a middle layer called the mesophyll. The gas exchange of carbon dioxide and oxygen occurs through small, regulated openings called stomata (singular: stoma), which also play roles in the regulation of gas exchange and water balance. The stomata are typically located on the underside of the leaf, which helps to minimize water loss due to high temperatures on the upper surface of the leaf. Each stoma is flanked by guard cells that regulate the opening and closing of the stomata by swelling or shrinking in response to osmotic changes.

P105
Sentence: El Niño causes the Pacific jet stream to move north.
Quote: El Niño causes the Pacific jet stream to move south and spread further east.
Paragraph: El Niño causes the Pacific jet stream to move south and spread further east. During winter, this leads to wetter conditions than usual in the Southern U.S. and warmer and drier conditions in the North.

P045
Sentence: The ocean bulges that the Moon's gravity causes create high tides.
Quote: These bulges create high tides.
Paragraph: The Moon and Earth exert a gravitational pull on each other. On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon. These bulges create high tides. The low points are where low tides occur. (Graphic not to scale.)

P047
Sentence: During La Niña winters, the North and Canada tend to be wetter and colder.
Quote: The North and Canada tend to be wetter and colder.
Paragraph: La Niña causes the jet stream to move northward and to weaken over the eastern Pacific. During La Niña winters, the South sees warmer and drier conditions than usual. The North and Canada tend to be wetter and colder.

P009
Sentence: Antibiotics cure TB disease in almost all cases.
Quote: TB disease can almost always be cured with antibiotics.
Paragraph: TB disease (active TB) where you get sick from the TB germs. TB disease can almost always be cured with antibiotics. But if it's not treated properly, it can be fatal.

P019
Sentence: Photosynthesis powers 99 percent of Earth's ecosystems.
Quote: Therefore, photosynthesis powers 99 percent of Earth’s ecosystems.
Paragraph: The importance of photosynthesis is not just that it can capture sunlight’s energy. After all, a lizard sunning itself on a cold day can use the sun’s energy to warm up in a process called behavioral thermoregulation. In contrast, photosynthesis is vital because it evolved as a way to store the energy from solar radiation (the “photo-” part) to energy in the carbon-carbon bonds of carbohydrate molecules (the “-synthesis” part). Those carbohydrates are the energy source that heterotrophs use to power the synthesis of ATP via respiration. Therefore, photosynthesis powers 99 percent of Earth’s ecosystems. When a top predator, such as a wolf, preys on a deer (Figure 8.3), the wolf is at the end of an energy path that went from nuclear reactions on the surface of the sun, to visible light, to photosynthesis, to vegetation, to deer, and finally to the wolf.

P110
Sentence: In the North Atlantic, tropical cyclones are called typhoons.
Quote: In the North Atlantic, Eastern North Pacific and South Pacific Ocean, they are called"hurricanes".
Paragraph: Tropical cyclone is defined as a non-frontal, synoptic-scale cyclone developing over tropical and sub-tropical waters at any level and having a definitely organized circulation. In other parts of the world, these are referred to as hurricanes, typhoons or simply tropical cyclones depending on the region. In the North Atlantic, Eastern North Pacific and South Pacific Ocean, they are called"hurricanes". In the bay of Bengal, Arabian Sea and Western South Indian Ocean, the name is"cyclonic". In the eastern part of the Southern Indian Ocean, it is "willy-willy", and in the Western North Pacific Ocean, they are called "typhoons".

P055
Sentence: Tropical cyclones in the Western North Pacific Ocean are called typhoons.
Quote: In the eastern part of the Southern Indian Ocean, it is "willy-willy", and in the Western North Pacific Ocean, they are called "typhoons".
Paragraph: Tropical cyclone is defined as a non-frontal, synoptic-scale cyclone developing over tropical and sub-tropical waters at any level and having a definitely organized circulation. In other parts of the world, these are referred to as hurricanes, typhoons or simply tropical cyclones depending on the region. In the North Atlantic, Eastern North Pacific and South Pacific Ocean, they are called"hurricanes". In the bay of Bengal, Arabian Sea and Western South Indian Ocean, the name is"cyclonic". In the eastern part of the Southern Indian Ocean, it is "willy-willy", and in the Western North Pacific Ocean, they are called "typhoons".

P074
Sentence: Tropical cyclones begin to weaken as soon as they move inland.
Quote: They reach their greatest intensity while located over warm tropical water.
Paragraph: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears. They develop at latitudes usually greater than 5° from the equator. They reach their greatest intensity while located over warm tropical water. As soon as they move inland, they begin to weaken, but often not before they have caused great destruction.

P070
Sentence: In many countries of Northern Africa and the Middle East, more than 90% of the younger generation is literate.
Quote: We highlighted above the fact that most low and middle-income countries feature large differences in literacy rates across generations.
Paragraph: We highlighted above the fact that most low and middle-income countries feature large differences in literacy rates across generations. The visualization shows specifically how remarkably large these differences are in Northern Africa and the Middle East. Using UNESCO data, these maps show that in many countries in these regions, only less than a third of the older generation is literate – while in contrast, more than 90% of the younger generation is literate.

P030
Sentence: Demand depends on the ability to pay: a person who cannot pay has no effective demand.
Quote: Demand is also based on ability to pay. If you cannot pay for it, you have no effective demand.
Paragraph: Economists use the term demand to refer to the amount of some good or service consumers are willing and able to purchase at each price. Demand is fundamentally based on needs and wants—if you have no need or want for something, you won't buy it. While a consumer may be able to differentiate between a need and a want, from an economist’s perspective they are the same thing. Demand is also based on ability to pay. If you cannot pay for it, you have no effective demand. By this definition, a person who does not have a drivers license has no effective demand for a car.

P034
Sentence: A tropical cyclone gets its energy from the release of the latent heat of condensation.
Quote: The energy of the tropical cyclone is thus derived from the massive liberation of the latent heat of condensation.
Paragraph: Tropical cyclones are warm-core low pressure systems associated with a spiral inflow of mass at the bottom level and spiral outflow at the top level. They always form over oceans where sea surface temperature, also air temperatures are greater than 26°C. The air accumulates large amounts of sensible and latent heat as it spirals towards the center. It receives this heat from the sea and the exchange can occur rapidly, because of the large amount of spray thrown into the air by the wind. The energy of the tropical cyclone is thus derived from the massive liberation of the latent heat of condensation.

P073
Sentence: In the Western North Pacific Ocean, tropical cyclones are called typhoons.
Quote: Tropical cyclone is defined as a non-frontal, synoptic-scale cyclone developing over tropical and sub-tropical waters at any level and having a definitely organized circulation.
Paragraph: Tropical cyclone is defined as a non-frontal, synoptic-scale cyclone developing over tropical and sub-tropical waters at any level and having a definitely organized circulation. In other parts of the world, these are referred to as hurricanes, typhoons or simply tropical cyclones depending on the region. In the North Atlantic, Eastern North Pacific and South Pacific Ocean, they are called"hurricanes". In the bay of Bengal, Arabian Sea and Western South Indian Ocean, the name is"cyclonic". In the eastern part of the Southern Indian Ocean, it is "willy-willy", and in the Western North Pacific Ocean, they are called "typhoons".

P039
Sentence: The ash cloud from Pinatubo's June 15 eruption rose 35 kilometers into the air.
Quote: The ash cloud from this climactic eruption rose 22 miles (35 kilometers) into the air.
Paragraph: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material. The ash cloud from this climactic eruption rose 22 miles (35 kilometers) into the air. At lower altitudes, the ash was blown in all directions by the intense cyclonic winds of a coincidentally occurring typhoon, and winds at higher altitudes blew the ash southwestward. A blanket of volcanic ash (sand- and silt-size grains of volcanic minerals and glass) and larger pumice lapilli (frothy pebbles) blanketed the countryside. Fine ash fell as far away as the Indian Ocean, and satellites tracked the ash cloud several times around the globe.

P043
Sentence: Tuberculosis can also attack the kidneys, the spine, and the brain.
Quote: But it can also attack other parts of the body, including the kidneys, spine, and brain.
Paragraph: Tuberculosis (TB) is a bacterial disease that usually attacks the lungs. But it can also attack other parts of the body, including the kidneys, spine, and brain.

P023
Sentence: Automatic processing usually happens without conscious awareness.
Quote: Automatic processing is usually done without any conscious awareness.
Paragraph: If someone asks you what you ate for lunch today, more than likely you could recall this information quite easily. This is known as automatic processing, or the encoding of details like time, space, frequency, and the meaning of words. Automatic processing is usually done without any conscious awareness. Recalling the last time you studied for a test is another example of automatic processing. But what about the actual test material you studied? It probably required a lot of work and attention on your part in order to encode that information. This is known as effortful processing (Figure 8.3).

P031
Sentence: The law of demand says that the quantity demanded falls when the price rises.
Quote: Demand curves embody the law of demand: As the price increases, the quantity demanded decreases, and conversely, as the price decreases, the quantity demanded increases.
Paragraph: Demand curves will appear somewhat different for each product. They may appear relatively steep or flat, or they may be straight or curved. Nearly all demand curves share the fundamental similarity that they slope down from left to right. Demand curves embody the law of demand: As the price increases, the quantity demanded decreases, and conversely, as the price decreases, the quantity demanded increases.

P086
Sentence: La Niña usually lasts longer than El Niño.
Quote: La Niña causes the jet stream to move northward and to weaken over the eastern Pacific.
Paragraph: La Niña causes the jet stream to move northward and to weaken over the eastern Pacific. During La Niña winters, the South sees warmer and drier conditions than usual. The North and Canada tend to be wetter and colder.
