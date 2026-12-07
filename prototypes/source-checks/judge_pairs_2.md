# Pairs to judge, file 2 of 3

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

P092
Sentence: The Industrial Revolution began in Britain in the 18th century.
Quote: The data shows that improvements in literacy preceded the Industrial Revolution, and in many ways, the rise of living standards became only possible thanks to an increasingly better-educated public.
Paragraph: The data shows that improvements in literacy preceded the Industrial Revolution, and in many ways, the rise of living standards became only possible thanks to an increasingly better-educated public. Economic growth is possible when we better understand how to produce the things we need and translate these insights into technological improvements that allow us to produce them more efficiently. Both the development of new technologies (innovation) and their use in production relied on a much better-educated population.

P018
Sentence: Bacteria that make sugars with energy from inorganic chemical compounds are called chemoautotrophs.
Quote: A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P053
Sentence: The demand curve is the line that connects the graphed points of the demand schedule.
Quote: We graph these points, and the line connecting them is the demand curve (D).
Paragraph: The demand schedule shows that as price rises, quantity demanded decreases, and vice versa. We graph these points, and the line connecting them is the demand curve (D). The downward slope of the demand curve again illustrates the law of demand—the inverse relationship between prices and quantity demanded.

P066
Sentence: Photosynthesis releases oxygen.
Quote: These sugar molecules contain energy and the energized carbon that all living things need to survive.
Paragraph: Photosynthesis is a multi-step process that requires specific wavelengths of visible sunlight, carbon dioxide (which is low in energy), and water as substrates (Figure 8.4). After the process is complete, it releases oxygen and produces glyceraldehyde-3-phosphate (G3P), as well as simple carbohydrate molecules (high in energy) that can then be converted into glucose, sucrose, or any of dozens of other sugar molecules. These sugar molecules contain energy and the energized carbon that all living things need to survive.

P020
Sentence: Photosynthesis needs sunlight, carbon dioxide, and water.
Quote: Photosynthesis is a multi-step process that requires specific wavelengths of visible sunlight, carbon dioxide (which is low in energy), and water as substrates (Figure 8.4).
Paragraph: Photosynthesis is a multi-step process that requires specific wavelengths of visible sunlight, carbon dioxide (which is low in energy), and water as substrates (Figure 8.4). After the process is complete, it releases oxygen and produces glyceraldehyde-3-phosphate (G3P), as well as simple carbohydrate molecules (high in energy) that can then be converted into glucose, sucrose, or any of dozens of other sugar molecules. These sugar molecules contain energy and the energized carbon that all living things need to survive.

P010
Sentence: The bacteria that cause TB are called Mycobacterium tuberculosis.
Quote: TB is caused by bacteria (germs) called Mycobacterium tuberculosis.
Paragraph: TB is caused by bacteria (germs) called Mycobacterium tuberculosis. The germs spread from person to person through the air. People who have TB disease in their throat or lungs spread the germs in the air when they cough, sneeze, talk, or sing. If you breathe in the air that has the germs, you can get TB.

P078
Sentence: Plague spreads easily from person to person through coughing.
Quote: People usually become infected through the bite of an infected rodent flea or by handling an infected animal.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P062
Sentence: High tides occur where the oceans bulge toward the Moon and away from it.
Quote: The Moon and Earth exert a gravitational pull on each other.
Paragraph: The Moon and Earth exert a gravitational pull on each other. On Earth, the Moon’s gravitational pull causes the oceans to bulge out on both the side closest to the Moon and the side farthest from the Moon. These bulges create high tides. The low points are where low tides occur. (Graphic not to scale.)

P097
Sentence: Dengue is spread mainly by Aedes aegypti mosquitoes.
Quote: Mosquitoes spread dengue to people through bites.
Paragraph: Mosquitoes spread dengue to people through bites. Symptoms range from mild to severe. Dengue is common in many countries globally.

P056
Sentence: Before 1991, Mount Pinatubo had been quiet for about 500 years.
Quote: Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.
Paragraph: On July 16, 1990, a magnitude 7.8 earthquake (comparable in size to the great 1906 San Francisco, California, earthquake) struck about 60 miles (100 kilometers) northeast of Mount Pinatubo on the island of Luzon in the Philippines, shaking and squeezing the Earth's crust beneath the volcano. At Mount Pinatubo, this major earthquake caused a landslide, some local earthquakes, and a short-lived increase in steam emissions from a preexisting geothermal area, but otherwise the volcano seemed to be continuing its 500-year-old slumber undisturbed. In March and April 1991, however, molten rock (magma) rising toward the surface from more than 20 miles (32 kilometers) beneath Pinatubo triggered small earthquakes and caused powerful steam explosions that blasted three craters on the north flank of the volcano. Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.

P029
Sentence: In economics, demand is the amount of a good or service that consumers are willing and able to buy at each price.
Quote: Economists use the term demand to refer to the amount of some good or service consumers are willing and able to purchase at each price.
Paragraph: Economists use the term demand to refer to the amount of some good or service consumers are willing and able to purchase at each price. Demand is fundamentally based on needs and wants—if you have no need or want for something, you won't buy it. While a consumer may be able to differentiate between a need and a want, from an economist’s perspective they are the same thing. Demand is also based on ability to pay. If you cannot pay for it, you have no effective demand. By this definition, a person who does not have a drivers license has no effective demand for a car.

P116
Sentence: Naipapasa ang dengue sa tao sa pamamagitan ng kagat ng lamok.
Quote: Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan.
Paragraph: Ang dengue ay isang sakit na dulot ng virus. Naipapasa ito sa tao sa pamamagitan ng kagat ng lamok na Aedes. Kabilang sa mga sintomas nito ang mataas na lagnat, matinding sakit ng ulo, at pananakit ng kasukasuan. Walang tiyak na gamot laban sa dengue, kaya mahalaga ang maagang pagpapatingin sa doktor.

P035
Sentence: Tropical cyclones do not form in the South Atlantic Ocean, because of cooler sea surface temperatures and higher vertical wind shear.
Quote: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears.
Paragraph: Tropical cyclones can only form over oceans of the world except in the South Atlantic Ocean and the south eastern Pacific where a tropical cyclone could never be formed due to the cooler sea surface temperature and higher vertical wind shears. They develop at latitudes usually greater than 5° from the equator. They reach their greatest intensity while located over warm tropical water. As soon as they move inland, they begin to weaken, but often not before they have caused great destruction.

P050
Sentence: Semantic encoding was first demonstrated by William Bousfield in 1935.
Quote: It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words.
Paragraph: There are three types of encoding. The encoding of words and their meaning is known as semantic encoding. It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words. The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented. When they were asked to remember the words, they tended to recall them in categories, showing that they paid attention to the meanings of the words as they learned them.

P087
Sentence: Cyanobacteria were the first organisms on Earth to perform photosynthesis.
Quote: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2).
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P049
Sentence: Photosynthesis releases oxygen and produces glyceraldehyde-3-phosphate.
Quote: After the process is complete, it releases oxygen and produces glyceraldehyde-3-phosphate (G3P), as well as simple carbohydrate molecules (high in energy) that can then be converted into glucose, sucrose, or any of dozens of other sugar molecules.
Paragraph: Photosynthesis is a multi-step process that requires specific wavelengths of visible sunlight, carbon dioxide (which is low in energy), and water as substrates (Figure 8.4). After the process is complete, it releases oxygen and produces glyceraldehyde-3-phosphate (G3P), as well as simple carbohydrate molecules (high in energy) that can then be converted into glucose, sucrose, or any of dozens of other sugar molecules. These sugar molecules contain energy and the energized carbon that all living things need to survive.

P037
Sentence: The 1991 eruption of Mount Pinatubo produced giant mudflows and an ash cloud hundreds of miles across.
Quote: The eruption produced high-speed avalanches of hot ash and gas, giant mudflows, and a cloud of volcanic ash hundreds of miles across.
Paragraph: The second-largest volcanic eruption of this century, and by far the largest eruption to affect a densely populated area, occurred at Mount Pinatubo in the Philippines on June 15, 1991. The eruption produced high-speed avalanches of hot ash and gas, giant mudflows, and a cloud of volcanic ash hundreds of miles across. The impacts of the eruption continue to this day.

P032
Sentence: Demand refers to the whole curve, while quantity demanded refers to one point on it.
Quote: In short, demand refers to the curve and quantity demanded refers to a (specific) point on the curve.
Paragraph: In economic terminology, demand is not the same as quantity demanded. When economists talk about demand, they mean the relationship between a range of prices and the quantities demanded at those prices, as illustrated by a demand curve or a demand schedule. When economists talk about quantity demanded, they mean only a certain point on the demand curve, or one quantity on the demand schedule. In short, demand refers to the curve and quantity demanded refers to a (specific) point on the curve.

P065
Sentence: Animals and fungi are heterotrophs, which rely on the sugars that photosynthetic organisms produce.
Quote: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2).
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P025
Sentence: About 12% of the world population was literate two centuries ago.
Quote: We can see that two centuries ago, only a small elite of the world population had the ability to read and write – the best estimate is that 12% of the world population was literate.
Paragraph: We can see that two centuries ago, only a small elite of the world population had the ability to read and write – the best estimate is that 12% of the world population was literate. Over the course of the 19th century, global literacy more than doubled. And over the course of the 20th century the world achieved rapid progress in education. More than 4 out of 5 people are now able to read. Younger generations are better educated than ever before.

P119
Sentence: Ang Bulkang Mayon ay matatagpuan sa lalawigan ng Batangas.
Quote: Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol.
Paragraph: Ang Bulkang Mayon ay isang aktibong bulkan sa lalawigan ng Albay sa rehiyon ng Bikol. Kilala ito sa halos perpektong hugis-kono nito. Ito ang pinakaaktibong bulkan sa Pilipinas, at naitala ang unang pagputok nito noong 1616.

P036
Sentence: Dengue spreads to people through mosquito bites.
Quote: Mosquitoes spread dengue to people through bites.
Paragraph: Mosquitoes spread dengue to people through bites. Symptoms range from mild to severe. Dengue is common in many countries globally.

P083
Sentence: Treatment for TB disease usually lasts six to nine months.
Quote: The treatment for both inactive TB infection and TB disease is antibiotics.
Paragraph: The treatment for both inactive TB infection and TB disease is antibiotics. To make sure you get rid of all the TB germs in your body, it's very important to follow the directions for taking your medicine.

P067
Sentence: Carbon dioxide and oxygen pass in and out of a leaf through small openings called stomata.
Quote: In plants, photosynthesis generally takes place in leaves, which consist of several layers of cells.
Paragraph: In plants, photosynthesis generally takes place in leaves, which consist of several layers of cells. The process of photosynthesis occurs in a middle layer called the mesophyll. The gas exchange of carbon dioxide and oxygen occurs through small, regulated openings called stomata (singular: stoma), which also play roles in the regulation of gas exchange and water balance. The stomata are typically located on the underside of the leaf, which helps to minimize water loss due to high temperatures on the upper surface of the leaf. Each stoma is flanked by guard cells that regulate the opening and closing of the stomata by swelling or shrinking in response to osmotic changes.

P057
Sentence: June 12, the day of Pinatubo's first spectacular eruption, is Philippine Independence Day.
Quote: From June 7 to 12, the first magma reached the surface of Mount Pinatubo.
Paragraph: From June 7 to 12, the first magma reached the surface of Mount Pinatubo. Because it had lost most of the gas contained in it on the way to the surface (like a bottle of soda pop gone flat), the magma oozed out to form a lava dome but did not cause an explosive eruption. However, on June 12 (Philippine Independence Day), millions of cubic yards of gas-charged magma reached the surface and exploded in the reawakening volcano's first spectacular eruption.

P003
Sentence: A magnitude 7.8 earthquake struck about 100 kilometers northeast of Mount Pinatubo on July 16, 1990.
Quote: On July 16, 1990, a magnitude 7.8 earthquake (comparable in size to the great 1906 San Francisco, California, earthquake) struck about 60 miles (100 kilometers) northeast of Mount Pinatubo on the island of Luzon in the Philippines, shaking and squeezing the Earth's crust beneath the volcano.
Paragraph: On July 16, 1990, a magnitude 7.8 earthquake (comparable in size to the great 1906 San Francisco, California, earthquake) struck about 60 miles (100 kilometers) northeast of Mount Pinatubo on the island of Luzon in the Philippines, shaking and squeezing the Earth's crust beneath the volcano. At Mount Pinatubo, this major earthquake caused a landslide, some local earthquakes, and a short-lived increase in steam emissions from a preexisting geothermal area, but otherwise the volcano seemed to be continuing its 500-year-old slumber undisturbed. In March and April 1991, however, molten rock (magma) rising toward the surface from more than 20 miles (32 kilometers) beneath Pinatubo triggered small earthquakes and caused powerful steam explosions that blasted three craters on the north flank of the volcano. Thousands of small earthquakes occurred beneath Pinatubo through April, May, and early June, and many thousand tons of noxious sulfur dioxide gas were also emitted by the volcano.

P042
Sentence: Today plague is rare, but it still causes illness in rural areas of the western United States.
Quote: Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P007
Sentence: Plague killed millions of people in Europe during the Middle Ages.
Quote: Plague is infamous for killing millions of people in Europe during the Middle Ages.
Paragraph: Plague is a disease that affects humans and other mammals. It is caused by the bacterium, Yersinia pestis. People usually become infected through the bite of an infected rodent flea or by handling an infected animal. Plague can be cured with antibiotics, but these must be given promptly to prevent serious illness or death. Plague is infamous for killing millions of people in Europe during the Middle Ages. Nowadays, it is a rare but persistent cause of illness in rural areas in the western United States and certain regions of Africa and Asia.

P044
Sentence: TB disease can be fatal if it is not treated properly.
Quote: But if it's not treated properly, it can be fatal.
Paragraph: TB disease (active TB) where you get sick from the TB germs. TB disease can almost always be cured with antibiotics. But if it's not treated properly, it can be fatal.

P080
Sentence: Antibiotics cure every case of TB disease.
Quote: TB disease can almost always be cured with antibiotics.
Paragraph: TB disease (active TB) where you get sick from the TB germs. TB disease can almost always be cured with antibiotics. But if it's not treated properly, it can be fatal.

P046
Sentence: Scientific instruments can detect the slight change that the Moon's gravity makes to the shape of the solid Earth.
Quote: This effect on the solid Earth can be detected by scientific instruments, but we can watch the same changes to Earth’s oceans just by visiting the beach.
Paragraph: When you see the tide roll in or out, what you’re really seeing is a cycle of small changes to the distribution of our planet’s oceans. As the Moon’s gravity tugs at Earth, it shifts Earth’s mass, distorting its shape ever so slightly into that of a football ― elongated at the equator and shortened at the poles. This effect on the solid Earth can be detected by scientific instruments, but we can watch the same changes to Earth’s oceans just by visiting the beach.

P068
Sentence: Automatic processing encodes details such as time, space, frequency, and the meaning of words.
Quote: Automatic processing is usually done without any conscious awareness.
Paragraph: If someone asks you what you ate for lunch today, more than likely you could recall this information quite easily. This is known as automatic processing, or the encoding of details like time, space, frequency, and the meaning of words. Automatic processing is usually done without any conscious awareness. Recalling the last time you studied for a test is another example of automatic processing. But what about the actual test material you studied? It probably required a lot of work and attention on your part in order to encode that information. This is known as effortful processing (Figure 8.3).

P084
Sentence: The bulge on the far side of Earth comes from the centrifugal force of Earth's rotation.
Quote: This happens because the Moon’s gravity affects the entire Earth, pulling at every point on our planet.
Paragraph: It might seem strange that the ocean would bulge on the side farthest from the Moon as well as the side closest to it. This happens because the Moon’s gravity affects the entire Earth, pulling at every point on our planet. The strongest pull occurs on the points closest to the Moon, and the weakest on the points farthest away, but every bit of water is affected.

P069
Sentence: Bousfield's experiment used 60 words that were divided into 4 categories of meaning.
Quote: The encoding of words and their meaning is known as semantic encoding.
Paragraph: There are three types of encoding. The encoding of words and their meaning is known as semantic encoding. It was first demonstrated by William Bousfield (1935) in an experiment in which he asked people to memorize words. The 60 words were actually divided into 4 categories of meaning, although the participants did not know this because the words were randomly presented. When they were asked to remember the words, they tended to recall them in categories, showing that they paid attention to the meanings of the words as they learned them.

P022
Sentence: Encoding is the input of information into the memory system.
Quote: We get information into our brains through a process called encoding, which is the input of information into the memory system.
Paragraph: We get information into our brains through a process called encoding, which is the input of information into the memory system. Once we receive sensory information from the environment, our brains label or code it. We organize the information with other similar information and connect new concepts to existing concepts. Encoding information occurs through automatic processing and effortful processing.

P071
Sentence: Quantity demanded means a single point on the demand curve.
Quote: In economic terminology, demand is not the same as quantity demanded.
Paragraph: In economic terminology, demand is not the same as quantity demanded. When economists talk about demand, they mean the relationship between a range of prices and the quantities demanded at those prices, as illustrated by a demand curve or a demand schedule. When economists talk about quantity demanded, they mean only a certain point on the demand curve, or one quantity on the demand schedule. In short, demand refers to the curve and quantity demanded refers to a (specific) point on the curve.

P102
Sentence: Tuberculosis is a viral disease.
Quote: Tuberculosis (TB) is a bacterial disease that usually attacks the lungs.
Paragraph: Tuberculosis (TB) is a bacterial disease that usually attacks the lungs. But it can also attack other parts of the body, including the kidneys, spine, and brain.

P048
Sentence: Plants, algae, and cyanobacteria are called photoautotrophs because they use light to make their own food.
Quote: Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”).
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P106
Sentence: Fungi are photoautotrophs that make their own food from light.
Quote: Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs.
Paragraph: Plants, algae, and a group of bacteria called cyanobacteria are the only organisms capable of performing photosynthesis (Figure 8.2). Because they use light to manufacture their own food, they are called photoautotrophs (literally, “self-feeders using light”). Other organisms, such as animals, fungi, and most other bacteria, are termed heterotrophs (“other feeders”), because they must rely on the sugars produced by photosynthetic organisms for their energy needs. A third very interesting group of bacteria synthesize sugars, not by using sunlight’s energy, but by extracting energy from inorganic chemical compounds. For this reason, they are referred to as chemoautotrophs.

P005
Sentence: The June 15 eruption of Pinatubo ejected more than 5 cubic kilometers of material.
Quote: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material.
Paragraph: When even more highly gas charged magma reached Pinatubo's surface on June 15, the volcano exploded in a cataclysmic eruption that ejected more than 1 cubic mile (5 cubic kilometers) of material. The ash cloud from this climactic eruption rose 22 miles (35 kilometers) into the air. At lower altitudes, the ash was blown in all directions by the intense cyclonic winds of a coincidentally occurring typhoon, and winds at higher altitudes blew the ash southwestward. A blanket of volcanic ash (sand- and silt-size grains of volcanic minerals and glass) and larger pumice lapilli (frothy pebbles) blanketed the countryside. Fine ash fell as far away as the Indian Ocean, and satellites tracked the ash cloud several times around the globe.
