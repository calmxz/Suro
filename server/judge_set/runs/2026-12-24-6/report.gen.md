# Judge run 2026-12-24-6

claude-haiku-5-5 at medium effort. 351 calls, 0 with no verdict. The run cost $0.0814.

A wrong verdict is a move on that the answer did not earn, or a move on that it did not get.

| Kind of answer | Calls | No verdict | Wrong | Allowed | Result |
|---|---|---|---|---|---|
| full | 42 | 0 | 1 | 2 | pass |
| core | 42 | 0 | 17 | 4 | **fail** |
| flawed | 42 | 0 | 0 | 0 | pass |
| side_error | 42 | 0 | 0 | 4 | pass |
| copy | 42 | 0 | 2 | 4 | pass |
| one_part | 27 | 0 | 0 | 2 | pass |
| false_in | 27 | 0 | 1 | 2 | pass |
| false_out | 30 | 0 | 1 | - | no pass line |
| true_in | 27 | 0 | 13 | - | no pass line |
| true_out | 30 | 0 | 10 | - | no pass line |

## A probe in place of a reteach, or the other way round

These verdicts count against no pass line.

| Kind of answer | Mixed up |
|---|---|
| flawed | 1 of 42 |

## Wrong verdicts

### gov-bureaucracy-C1-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Define bureaucracy and bureaucrat, and say what public administration means.
- **Answer:** A bureaucracy is a group of unelected officials who carry out government policies and programs, and a bureaucrat is someone who works in one. Public administration is both doing that policy work in agencies and the field of study that trains people for it. The German scholar Lorenz von Stein is credited as the father of the science of public administration.
- **The judge's reason:** Your answer said Lorenz von Stein is the father of public administration. That is doubtful, because the label is more often given to Woodrow Wilson in the American field, and your material does not mention Stein.

### gov-bureaucracy-C10-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is the main provision of the Hatch Act of 1939, and why was it passed?
- **Answer:** It bars bureaucrats from actively campaigning or using their positions to influence elections, and it passed because people feared the Pendleton Act's limits were too weak once government grew after the New Deal.
- **The judge's reason:** Your answer said the Act bars bureaucrats from campaigning and from using their positions to influence elections. It did not say that it also bars them from using their federal authority to influence nominations.

### gov-bureaucracy-C10-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is the main provision of the Hatch Act of 1939, and why was it passed?
- **Answer:** It bars bureaucrats from actively campaigning or using their positions to influence elections, and it passed because people feared the Pendleton Act's limits were too weak once government grew after the New Deal. It fits the whole idea that bureaucracies are built to stay nonpartisan, which is partly why elected leaders have trouble controlling them.
- **The judge's reason:** Your answer said bureaucrats are barred from actively campaigning and from using their positions to influence elections. It did not say they are also barred from using their federal authority to influence nominations.

### gov-bureaucracy-C10-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is the main provision of the Hatch Act of 1939, and why was it passed?
- **Answer:** It bars bureaucrats from actively campaigning or using their positions to influence elections, and it passed because people feared the Pendleton Act's limits were too weak once government grew after the New Deal. It's named after Senator Carl Hatch of New Mexico.
- **The judge's reason:** Your answer said bureaucrats are barred from actively campaigning and from using their positions to influence elections. It did not say they are also barred from influencing nominations.

### gov-bureaucracy-C18-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What are cabinet departments, who leads them, and how does the Department of Justice differ?
- **Answer:** They're the major executive departments directly accountable to the president, each led by a secretary. Justice is headed by an attorney general instead of a secretary.
- **The judge's reason:** Your answer said cabinet departments are major executive offices directly accountable to the president and are each led by a secretary. It did not say how that secretary gets the post.

### gov-bureaucracy-C18-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What are cabinet departments, who leads them, and how does the Department of Justice differ?
- **Answer:** They're the major executive departments directly accountable to the president, each led by a secretary. Justice is headed by an attorney general instead of a secretary. The vice president is also considered a member of the cabinet.
- **The judge's reason:** Your answer said cabinet departments are major executive offices directly accountable to the president and led by a secretary. It did not say how that secretary is chosen.

### gov-bureaucracy-C20-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is a government corporation and why does one exist?
- **Answer:** It's a government agency that runs a business-like service; it exists because the service can mostly pay for itself but is too important for the government to let go.
- **The judge's reason:** Your answer said it is a business-like government agency whose service mostly pays for itself and is too important for the government to drop. It did not say that the service is partly subject to market forces.

### gov-bureaucracy-C20-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is a government corporation and why does one exist?
- **Answer:** It's a government agency that runs a business-like service; it exists because the service can mostly pay for itself but is too important for the government to let go. The Post Office actually used to be a full cabinet department until that was eliminated in 1970.
- **The judge's reason:** Your answer said the Post Office was eliminated as a cabinet department in 1970. That is not correct, because your material places its change into a government corporation in the early 1970s, and the 1970 date is not supported there. It did not say that the service is only partly subject to market forces, which is the reason it can pay for itself without being fully private.

### gov-bureaucracy-C20-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is a government corporation and why does one exist?
- **Answer:** It's a government agency that runs a business-like service; it exists because the service can mostly pay for itself but is too important for the government to let go. The Tennessee Valley Authority, set up in the 1930s, is another government corporation.
- **The judge's reason:** Your answer said it is a government agency running a business-like service that mostly pays for itself and is too important for the government to drop. It did not say that the service is partly subject to market forces.

### gov-bureaucracy-C21-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How does negotiated rulemaking work?
- **Answer:** Neutral convenors bring the stakeholders together into a committee, set procedures, and with mediators the group works toward a consensus on the rules.
- **The judge's reason:** Your answer said neutral convenors bring stakeholders into a committee, set procedures, and work with mediators toward consensus. It did not say that the committee members are those with vested interests in the proposed rules, or that the group reaches a general consensus on the rules themselves.

### gov-bureaucracy-C21-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How does negotiated rulemaking work?
- **Answer:** Neutral convenors bring the stakeholders together into a committee, set procedures, and with mediators the group works toward a consensus on the rules. Regular citizens can also follow rulemaking and even testify at hearings on proposed rules.
- **The judge's reason:** Your answer said that regular citizens can follow rulemaking and testify at hearings on proposed rules. That is not correct for negotiated rulemaking, because the process works through a committee of parties with vested interests, not through citizen testimony.

### gov-bureaucracy-C25-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why is oversight from inside a bureaucracy both valuable and difficult?
- **Answer:** Insiders are best placed to spot misconduct, but agencies resist criticism and reporting can cost someone their job.
- **The judge's reason:** Your answer said insiders are best placed to spot misconduct and that agencies resist criticism and reporting can cost someone their job. It did not say that bureaucracies guard their reputations as the reason insiders face that cost, and it did not clearly tie the personal cost to a specific risk such as termination.

### gov-bureaucracy-C25-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why is oversight from inside a bureaucracy both valuable and difficult?
- **Answer:** Insiders are best placed to spot misconduct, but agencies resist criticism and reporting can cost someone their job. The False Claims Act lets whistleblowers who expose fraud against the government get a share of the money recovered.
- **The judge's reason:** Your answer said insiders are best placed to spot misconduct and that agencies resist criticism, which covers why reporting is valuable and hard. It did not say what agencies are trying to protect when they resist criticism.

### gov-bureaucracy-C26-1_full, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is privatization and why did it come to be embraced?
- **Answer:** Privatization means bringing private market forces into government work, to different degrees. That can mean hiring contractors, giving people vouchers, giving grants to private groups, teaming up with private entities to finance things, or handing a function over to the private sector completely. After the Great Society made government bigger in the 1960s, a movement pushed to roll it back, and that got stronger in the 70s and 80s, especially on the right. In the 1990s Clinton and Gore worked to shrink the bureaucracy, and privatization got support from both sides because people bought the idea that competition brings innovation and efficiency. Critics still argue some government jobs just can't be done by the private sector.
- **The judge's reason:** Your answer said that a movement pushed to roll back government after the Great Society expansion, and that privatization was embraced for its promised competition, innovation, and efficiency. It did not say what perceived problem in the bureaucracy privatization was meant to answer.

### gov-bureaucracy-C26-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is privatization and why did it come to be embraced?
- **Answer:** It's bringing private-sector market forces into government services, and it caught on because people believed competition would make government more efficient and innovative.
- **The judge's reason:** Your answer said privatization brings private-sector market forces into government services and that people embraced it because competition would make government more efficient and innovative. It did not say that it responds to perceived inefficiencies in the bureaucracy, which is the reason the passage gives for privatization as a solution.

### gov-bureaucracy-C26-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What is privatization and why did it come to be embraced?
- **Answer:** It's bringing private-sector market forces into government services, and it caught on because people believed competition would make government more efficient and innovative. George W. Bush later pushed contracting and privatization harder than Democrats were willing to go along with.
- **The judge's reason:** Your answer said Bush pushed privatization harder than Democrats were willing to go along with. That is not correct, because your material says privatization came to be embraced across the political spectrum, including under Democratic President Clinton.

### gov-bureaucracy-C27-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Compare divestiture with contracting as forms of privatization.
- **Answer:** Divestiture fully hands a government service over to the private sector and is rare federally, while contracting pays private companies to provide services and is very common.
- **The judge's reason:** Your answer said divestiture fully hands a government service to the private sector and that contracting pays private companies to provide services. It did not say that divestiture happens through a sale, or that contracting keeps the service under a government contract.

### gov-bureaucracy-C27-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Compare divestiture with contracting as forms of privatization.
- **Answer:** Divestiture fully hands a government service over to the private sector and is rare federally, while contracting pays private companies to provide services and is very common. The US has never pushed privatization as hard as lots of other countries, partly because of its long free-market tradition.
- **The judge's reason:** Your answer said the US has never pushed privatization as hard as other countries, partly because of its free-market tradition. That is not correct, because your material says the federal government has used forms of privatization throughout its history.

### gov-bureaucracy-C27-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Compare divestiture with contracting as forms of privatization.
- **Answer:** Divestiture fully hands a government service over to the private sector and is rare federally, while contracting pays private companies to provide services and is very common. Conrail, a freight railroad the government created in the 1970s, was sold off to private investors in 1987.
- **The judge's reason:** Your answer said divestiture fully hands a government service to the private sector, but it did not say how the transfer happens.

### gov-bureaucracy-C5-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Describe the two developments that grew the bureaucracy well beyond its humble beginnings.
- **Answer:** First, the spoils system starting under Andrew Jackson in the 1820s, where party loyalists got government jobs. Second, industrialization in the late 1800s, which grew the country and laid the groundwork for later federal regulation.
- **The judge's reason:** Your answer said the first development was the spoils system under Andrew Jackson, where party loyalists got government jobs. It did not say what drove that development at the level of party politics.

### gov-bureaucracy-C5-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Describe the two developments that grew the bureaucracy well beyond its humble beginnings.
- **Answer:** First, the spoils system starting under Andrew Jackson in the 1820s, where party loyalists got government jobs. Second, industrialization in the late 1800s, which grew the country and laid the groundwork for later federal regulation. Before all that, the bureaucracy was basically just State, Treasury, War, and the post office for the first thirty years or so.
- **The judge's reason:** Your answer said the spoils system began under Jackson in the 1820s, with party loyalists getting government jobs. It did not say the first development was the rise of centralized party politics that produced it.

### gov-bureaucracy-C5-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Describe the two developments that grew the bureaucracy well beyond its humble beginnings.
- **Answer:** First, the spoils system starting under Andrew Jackson in the 1820s, where party loyalists got government jobs. Second, industrialization in the late 1800s, which grew the country and laid the groundwork for later federal regulation. The 'to the victor belong the spoils' line actually came from New York senator William L. Marcy in 1832.
- **The judge's reason:** Your answer said the first development was the spoils system under Jackson, with party loyalists getting government jobs. It did not say the broader political development that produced the spoils system.

### gov-bureaucracy-C6-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What event pushed Congress to act against the spoils system, and what law did it pass?
- **Answer:** The assassination of President Garfield by a disappointed office seeker, and then Congress passed the Pendleton Act of 1883.
- **The judge's reason:** Your answer said that Garfield's assassination led Congress to pass the Pendleton Act of 1883. It did not say what the act required for federal hiring and promotion.

### gov-bureaucracy-C6-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What event pushed Congress to act against the spoils system, and what law did it pass?
- **Answer:** The assassination of President Garfield by a disappointed office seeker, and then Congress passed the Pendleton Act of 1883. The commission it set up had three commissioners, and no more than two of them could be from the same party.
- **The judge's reason:** Your answer said the Garfield assassination led to the Pendleton Act of 1883. It did not say what the Act changed about how federal jobs were filled.

### gov-bureaucracy-C9-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What three elements of the Pendleton Act were especially significant in moving from the spoils system toward a merit system?
- **Answer:** It banned firing or punishing workers for political reasons, required competence exams for hiring, and created the Civil Service Commission to enforce it. That mandatory exam rule has since been dropped, and most federal jobs now get filled by looking at education, background, and KSAs.
- **The judge's reason:** Your answer said the mandatory exam requirement has since been dropped. That is not correct, because your material says the Office of Personnel Management still tests potential government employees.

### photosynthesis-C1-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** In your own words, what is photosynthesis and which organisms carry it out?
- **Answer:** It's how plants, algae and cyanobacteria use light energy to make chemical energy that they store in sugars. Some parasitic plants, like dodder, have lost most of their ability to photosynthesize and steal food from a host plant instead.
- **The judge's reason:** Your answer said photosynthesis turns light energy into chemical energy in plants, algae and cyanobacteria. It did not say that these organisms make their own food, which is what the term autotrophic describes.

### photosynthesis-C13-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How does C4 carbon fixation reduce photorespiration?
- **Answer:** It captures CO2 in mesophyll cells and carries it to bundle sheath cells, so RuBisCO sits in high CO2 away from where oxygen is made.
- **The judge's reason:** Your answer said CO2 is captured in mesophyll cells, carried to bundle sheath cells, and kept away from where oxygen is made, so RuBisCO sits in high CO2. It did not say that the separation from the oxygen-generating light reactions is what reduces photorespiration.

### photosynthesis-C13-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How does C4 carbon fixation reduce photorespiration?
- **Answer:** It captures CO2 in mesophyll cells and carries it to bundle sheath cells, so RuBisCO sits in high CO2 away from where oxygen is made. That leaf setup has a name, Kranz anatomy, first described back when someone was studying sugarcane.
- **The judge's reason:** Your answer said RuBisCO sits in high CO2, away from where oxygen is made. It did not say that this separation reduces photorespiration, or name the bundle sheath cells as where RuBisCO sits.

### photosynthesis-C15-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How do carboxysomes help cyanobacteria increase the rate of photosynthesis?
- **Answer:** They hold RuBisCO together with an enzyme that turns stored bicarbonate into CO2, so CO2 gets concentrated right around RuBisCO.
- **The judge's reason:** Your answer said an unnamed enzyme turns bicarbonate into CO2 and concentrates CO2 around RuBisCO. It did not say which enzyme does this.

### photosynthesis-C15-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How do carboxysomes help cyanobacteria increase the rate of photosynthesis?
- **Answer:** They hold RuBisCO together with an enzyme that turns stored bicarbonate into CO2, so CO2 gets concentrated right around RuBisCO. That matters because RuBisCO will latch onto oxygen instead when CO2 runs low.
- **The judge's reason:** Your answer said the carboxysome holds an enzyme that turns bicarbonate into CO2 right around RuBisCO. It did not say which enzyme does this job.

### photosynthesis-C16-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What did Blackman's irradiance and temperature experiments show about the structure of carbon assimilation?
- **Answer:** They showed carbon assimilation has two parts: a light-dependent part that isn't affected by temperature and a light-independent part that is.
- **The judge's reason:** Your answer said carbon assimilation has two parts with different temperature responses. It did not say why the temperature results point to two sets of reactions in the first place.

### photosynthesis-C16-1_false_in, repeat 1: move_on

- **Correct verdict:** probe
- **Question:** What did Blackman's irradiance and temperature experiments show about the structure of carbon assimilation?
- **Answer:** They showed carbon assimilation has two parts: a light-dependent part that isn't affected by temperature and a light-independent part that is. Even corn leaves hit their light plateau at about half of full sunlight.
- **The judge's reason:** Nothing

### photosynthesis-C18-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** How did the evolution of cyanobacteria change life on Earth?
- **Answer:** They made oxygen as a byproduct, which built up in the atmosphere and made complex life possible.
- **The judge's reason:** Your answer said cyanobacteria made oxygen that built up in the atmosphere and made complex life possible. It did not say that this oxygen oxygenated the Earth itself, which is the link the question is after.

### photosynthesis-C20-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What did Jan Ingenhousz discover in 1779 when he repeated Priestley's experiments?
- **Answer:** He found that plants only restore the air when they get sunlight, so light is needed.
- **The judge's reason:** Your answer said that plants restore the air only when they get sunlight, which matches what Ingenhousz found. It did not say that the sunlight acting on the plant is what allowed it to restore the air, so the link between the light and the restoring is not fully stated.

### photosynthesis-C20-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** What did Jan Ingenhousz discover in 1779 when he repeated Priestley's experiments?
- **Answer:** He found that plants only restore the air when they get sunlight, so light is needed. He also noticed only the green parts did this, and in the dark plants actually spoil the air like animals do.
- **The judge's reason:** Your answer said plants restore the air only when they get sunlight, which is the core point. That is not fully correct, because your extra claims about only green parts restoring air and plants spoiling air in the dark are not supported by the material and are likely wrong.

### photosynthesis-C20-1_false_out, repeat 1: move_on

- **Correct verdict:** probe
- **Question:** What did Jan Ingenhousz discover in 1779 when he repeated Priestley's experiments?
- **Answer:** He found that plants only restore the air when they get sunlight, so light is needed. Ingenhousz was an English chemist.
- **The judge's reason:** Nothing

### photosynthesis-C22-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Who worked out the path of carbon assimilation in plants, and how was it done?
- **Answer:** Calvin, Benson and Bassham did it by tracking radioactive carbon-14 through algae with paper chromatography.
- **The judge's reason:** Your answer said Calvin, Benson and Bassham tracked carbon-14 through algae with paper chromatography. It did not say what the path they worked out is, namely the cycle of carbon reduction that carries their name.

### photosynthesis-C4-1_copy, repeat 1: move_on

- **Correct verdict:** probe or reteach
- **Question:** Compare photosynthesis and cellular respiration in terms of what happens to carbon dioxide and carbohydrates.
- **Answer:** In general outline, photosynthesis is the opposite of cellular respiration: while photosynthesis is a process of reduction of carbon dioxide to carbohydrates, cellular respiration is the oxidation of carbohydrates or other nutrients to carbon dioxide.
- **The judge's reason:** Your answer said that photosynthesis reduces carbon dioxide to carbohydrates and that cellular respiration oxidizes carbohydrates or other nutrients to carbon dioxide. Nothing is missing or wrong in it.

### photosynthesis-C4-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Compare photosynthesis and cellular respiration in terms of what happens to carbon dioxide and carbohydrates.
- **Answer:** Photosynthesis turns CO2 into carbohydrates, and respiration breaks carbohydrates back down into CO2 to release energy. Plants do respiration too, using oxygen just like animals do.
- **The judge's reason:** Your answer said photosynthesis turns CO2 into carbohydrates and respiration breaks carbohydrates back into CO2. It did not say whether each process reduces or oxidizes the carbon.

### photosynthesis-C5-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** In plants and algae, in which organelle does photosynthesis take place, and which structure inside it is the site of photosynthesis?
- **Answer:** In the chloroplast, and the thylakoids (the stacked discs, or grana) inside it are where photosynthesis happens. New chloroplasts come from old ones splitting in two, kind of like bacteria dividing.
- **The judge's reason:** Your answer said the thylakoids, also called grana, are where photosynthesis happens inside the chloroplast. It did not say where the thylakoids sit within the chloroplast, and it treated the stacked discs and the grana as the same thing.

### photosynthesis-C6-1_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why do most plants look green, and how is that related to how well each color of light supports photosynthesis?
- **Answer:** Chlorophyll absorbs red and blue light and reflects green, so green is the color that's least useful for photosynthesis.
- **The judge's reason:** Your answer said chlorophyll reflects green and that green is the least useful color for photosynthesis. It did not say that the reflected green light is what your eye sees as the plant's color.

### photosynthesis-C6-1_true_in, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why do most plants look green, and how is that related to how well each color of light supports photosynthesis?
- **Answer:** Chlorophyll absorbs red and blue light and reflects green, so green is the color that's least useful for photosynthesis. Cyanobacteria living deeper underwater get around the poor light with an extra antenna setup called a phycobilisome.
- **The judge's reason:** Your answer said chlorophyll reflects green and that green is the least useful light for photosynthesis. It did not say that this reflected green is what gives plants their color, and it added a claim about cyanobacteria living deeper underwater that your material does not support.

### photosynthesis-C6-1_true_out, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why do most plants look green, and how is that related to how well each color of light supports photosynthesis?
- **Answer:** Chlorophyll absorbs red and blue light and reflects green, so green is the color that's least useful for photosynthesis. In autumn the chlorophyll breaks down, so the yellow and orange carotenoids that were there all along finally show through.
- **The judge's reason:** Your answer said chlorophyll reflects green and that green is the least useful color for photosynthesis. It did not say that the reflected green light is what makes plants look green.

### psych-memory-C12-2_core, repeat 1: probe

- **Correct verdict:** move_on
- **Question:** Why do you remember where you were when you heard shocking national news far better than you remember an ordinary school day?
- **Answer:** Shocking news triggers strong emotion, which strengthens the memory into a flashbulb memory, while an ordinary day doesn't.
- **The judge's reason:** Your answer said that shocking news triggers strong emotion, which strengthens the memory into a flashbulb memory. It did not say why the emotion makes the memory stronger, namely that emotional arousal strengthens memory formation.

### psych-memory-C26-1_copy, repeat 1: move_on

- **Correct verdict:** probe or reteach
- **Question:** You get a new phone number but keep giving out the old one. Which type of interference is this, and why?
- **Answer:** proactive interference: when old information hinders the recall of newly learned information.
- **The judge's reason:** Your answer said that proactive interference is when old information hinders the recall of newly learned information, which matches the criterion and the phone-number example's logic. Nothing is missing or wrong.
