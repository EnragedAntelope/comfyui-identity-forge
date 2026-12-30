"""Which ethnicity ``Full character`` states for a cosplay entry.

Skin tone alone does not settle a face: "very pale skin" with black hair was drawn as
an East Asian Wednesday Addams on some seeds. So the canon character's ethnicity is
stated whenever the source gives one, or plainly shows one.

* :data:`ETHNICITY_GROUPS` names characters one by one. A nationality is used where the
  source states it; "Caucasian", "Black", "Latina" and the like where it only shows it.
  The ``""`` group states nothing on purpose (mixed, unclear or not human).
* :data:`FRANCHISE_ETHNICITY` covers the rest of a cast that shares one: it applies only
  to an entry that states a fair skin tone (:data:`FAIR_TONES`), so a new character with
  any other skin tone is never mislabelled by its franchise.
* A made-up world with no such peoples (Naruto, Final Fantasy, Genshin Impact) gets
  nothing.

An entry may pin ``ethnicity`` in its own ``physique`` or in one look's ``physique``
instead; it then must not be named here. ``tests/validate_data.py`` checks every name.
"""

from __future__ import annotations

FAIR_TONES = frozenset({"porcelain", "very pale", "pale", "fair", "light"})

FRANCHISE_GROUPS: dict[str, tuple[str, ...]] = {
    "Caucasian": (
        "101 Dalmatians", "A Clockwork Orange", "Aeon Flux", "Alien",
        "Anne of Green Gables", "Arcane", "Archer", "Archie",
        "Attack of the 50 Foot Woman", "Attack on Titan", "Austin Powers",
        "Back to the Future", "Baldur's Gate 3", "Barbarella", "Barbie",
        "Battlestar Galactica", "Bayonetta",
        "Beetlejuice", "Berserk", "Betty Boop", "Big Boy", "BioShock", "Black Butler",
        "Black Swan", "Blade Runner", "Bloodborne", "BloodRayne", "Bob's Burgers",
        "Borderlands", "Breakfast at Tiffany's", "Buck Rogers",
        "Buffy the Vampire Slayer", "Cap'n Crunch", "Captain Planet", "Carrie",
        "Castlevania", "Charlie and the Chocolate Factory", "Child's Play", "Cinderella",
        "Clueless", "Cool World", "Coraline", "Danger Girl", "Danny Phantom", "Daria",
        "Dark Souls", "Devil May Cry", "Elden Ring", "M3GAN", "Scream", "Shrek",
        "Space Ghost", "The Smurfs", "The Tick",
        "DC", "Dead Space", "Despicable Me", "Deus Ex",
        "Dexter's Laboratory", "Dick Tracy", "Dishonored", "Doctor Who", "Doom",
        "Dr. Jekyll and Mr. Hyde", "Dragon Age", "Dragon's Lair", "Dune",
        "Edward Scissorhands", "Empowered", "Escape from New York", "Evil Dead",
        "Fairy Tales", "Family Guy", "Farscape", "Firefly", "Flash Gordon", "Folklore",
        "Friday the 13th", "Fullmetal Alchemist", "Futurama", "Game of Thrones", "Gen13",
        "Ghostbusters", "G.I. Joe", "Gone with the Wind", "Grease", "Halloween",
        "Harry Potter", "Harvey Birdman, Attorney at Law", "Heavy Metal", "Hellboy",
        "Hey Arnold!", "Hitman", "Hocus Pocus", "Horizon", "Hotel Transylvania",
        "I Dream of Jeannie", "I Love Lucy", "Image", "IT", "James Bond",
        "Jem and the Holograms", "Josie and the Pussycats", "Judge Dredd", "KFC",
        "Kick-Ass", "Kill Bill", "Kim Possible", "Labyrinth", "Legally Blonde", "Legend",
        "Little House on the Prairie", "Little Nightmares", "Little Orphan Annie",
        "Lollipop Chainsaw", "Looney Tunes", "Lucky Luke", "Magic: The Gathering",
        "Marvel", "Mass Effect", "Masters of the Universe", "McDonald's", "Metal Gear",
        "Metroid", "Mistress of the Dark", "Monkey Island", "Monsters vs. Aliens",
        "Mork & Mindy", "Mr. Clean", "Nancy Drew", "Pee-wee's Playhouse", "Peanuts",
        "Penny Dreadful", "Peter Pan", "Phineas and Ferb", "Pirates of the Caribbean",
        "Popeye", "Pulp Fiction", "Rainbow Brite", "Red Dead Redemption", "Red Sonja",
        "Resident Evil", "Rick and Morty", "RoboCop", "Rocky and Bullwinkle", "Saw",
        "Scooby-Doo", "Scott Pilgrim", "Silent Hill", "Sin City", "Skullgirls",
        "Sleeping Beauty", "South Park", "Space Ace", "Spaceballs", "Splinter Cell",
        "Spy x Family", "Star Trek", "Star Wars", "StarCraft", "Stranger Things",
        "Sweeney Todd", "Tangled", "Tarzan", "Terrifier", "The Addams Family",
        "The Adventures of Tintin", "The BFG", "The Big Lebowski", "The Boys",
        "The Brady Bunch", "The Craft", "The Crow", "The Fifth Element",
        "The Flintstones", "The Green Hornet", "The Handmaid's Tale", "The Hunger Games",
        "The Incredibles", "The Jetsons", "The Last of Us", "The Little Mermaid",
        "The Lone Ranger", "The Lord of the Rings", "The Magic School Bus",
        "The Munsters", "The Owl House", "The Partridge Family", "The Phantom",
        "The Ring", "The Rocketeer", "The Rocky Horror Picture Show", "The Sandman",
        "The Secret Saturdays", "The Shadow", "The Silence of the Lambs", "The Spirit",
        "The Terminator", "The Texas Chain Saw Massacre", "The Venture Bros",
        "The Warriors", "The Witcher", "The Wizard of Oz", "Thunderbirds", "TMNT",
        "Top Cow", "Toy Story", "Tron", "Underworld", "Universal Monsters", "Up",
        "Vampirella", "Wacky Races", "Watchmen", "Wendy's", "Where's Waldo?",
        "Who Framed Roger Rabbit", "WildStorm", "Winnie the Pooh", "Witchblade",
        "World of Warcraft", "Wreck-It Ralph",
        "Xena: Warrior Princess", "Youngblood",
    ),
    "Japanese": (
        "A Certain Scientific Railgun", "Akira", "Bleach", "Bocchi the Rock!",
        "Crusade Comics", "Danganronpa", "Dandadan", "Death Note", "Demon Slayer",
        "Dr. Stone", "Food Wars", "Future Diary", "Ghost in the Shell",
        "Highschool of the Dead", "Inuyasha", "Jujutsu Kaisen", "Kaiju No. 8",
        "Kakegurui", "Kill la Kill", "Lycoris Recoil", "Madoka Magica",
        "Magic Knight Rayearth", "Medaka Box", "Monogatari", "My Dress-Up Darling",
        "My Hero Academia", "Nana", "Oshi no Ko", "Persona", "Prison School",
        "Ranma 1/2", "Rascal Does Not Dream of Bunny Girl Senpai", "Rent-a-Girlfriend",
        "Revolutionary Girl Utena", "Rurouni Kenshin", "Sailor Moon", "Saint Seiya",
        "Space Battleship Yamato", "Steins;Gate", "Super Sonico", "Your Lie in April",
        "Tokyo Ghoul", "Yu Yu Hakusho", "Yu-Gi-Oh!",
    ),
    "Korean": ("KPop Demon Hunters", "Solo Leveling", "Squid Game"),
    "French": ("Beauty and the Beast", "Clair Obscur: Expedition 33",
               "Miraculous Ladybug", "The Hunchback of Notre Dame"),
    "English": ("Alice in Wonderland", "Mary Poppins", "Professor Layton",
                "Sherlock Holmes"),
    "Scottish": ("Brave", "Braveheart", "Hellblade"),
    "Greek": ("Hades", "Hercules"),
    "Norwegian": ("Frozen",),
    "Russian": ("Anastasia",),
    "Swedish": ("Pippi Longstocking", "The Girl with the Dragon Tattoo"),
    "German": ("Snow White",),
    "Spanish": ("Zorro",),
}

ETHNICITY_GROUPS: dict[str, tuple[str, ...]] = {
    # Nothing stated: mixed or left open by the source, or not a human face.
    "": (
        "Ming the Merciless", "Invincible", "Omni-Man", "Neo", "Solid Snake", "Namor",
        "Sabine Wren", "Captain Rex", "Ki-Adi-Mundi", "Jinx (Teen Titans)",
        "Roy Mustang", "Greed", "Lust", "Queen Beryl", "Grimmjow",
        "Nelliel Tu Odelschwanck", "Ulquiorra Cifer", "Aigis", "Ann Takamaki",
        "Nui Harime", "Ragyo Kiryuin", "L Lawliet", "Alice Nakiri", "Kate Takenomiya",
        "Kiss-Shot Acerola-Orion Heart-Under-Blade", "Hiei", "Dark Magician Girl",
        "Dark Magician", "Fate Testarossa", "Inuyasha", "Sesshomaru",
        "Buzz Lightyear", "Raven", "Judge Dredd", "The Night King", "Zero Suit Samus",
        "Samus Aran (Power Suit)", "Vanellope von Schweetz", "Isuzu Sento",
        "Plain Doll",
        "Zasalamel", "Fujin", "Rain", "Khameleon", "Sareena", "Geras", "Reiko",
        "Damian Wayne", "Morbius", "Mahito",
        "Mister Mxyzptlk",
    ),
    # Fair-skinned defaults do not reach these: a tanned or olive skin, or a franchise
    # whose cast is mixed.
    "Caucasian": (
        "Shanna the She-Devil", "Catwoman", "Aquaman", "Giganta",
        "Wonder Girl (Cassie Sandsmark)", "He-Man", "Indiana Jones", "Johnny Bravo",
        "Duke Nukem (video game)", "Conan the Barbarian", "Sheena", "Stripperella",
        "Abbey Chase", "Sydney Savage", "Sadie Adler", "Popeye", "Tina Armstrong",
        "Bass Armstrong", "Nick Carlyle", "Honey Ryder", "Tarzan", "Jack Sparrow",
        "Tinker Bell", "Cassidy", "Jennifer Check", "Batman", "Joker",
        "Ashe (Overwatch)", "Soldier 76", "Guile", "Poison", "Crimson Viper",
        "Cody Travers", "Johnny Cage", "Sonya Blade", "Cassie Cage", "Mila", "Rachel",
        "Terry Bogard", "Geese Howard", "B. Jenet", "Paul Phoenix", "Lili",
        "Alisa Bosconovitch", "Aunt Cass", "Engineer (Team Fortress 2)",
        "Johnny Silverhand", "Asuka Langley Soryu", "Lelouch vi Britannia",
        "Barnaby Brooks Jr.", "Sarah Bryant", "Kiki", "Howl", "Lexa", "Laura Ingalls",
        "Setsuka", "Freya", "Madeline", "Gwen Tennyson", "Travis Touchdown",
        "Yvette the Maid", "Trinity", "Agent Smith", "Atom Eve", "Rex Splode",
        "Imperator Furiosa", "Chris Redfield", "Lucky Luke", "Coach Brunt",
        "Tigress (Carmen Sandiego)", "Inspector Gadget",
        "Jason Duval", "Mandy (GTA VI)", "Jonah Hex", "Azwel", "Trevor Philips", "Blue Mary",
        "Andy Bogard", "Rock Howard", "Vanessa", "Whip", "Mature", "Heidern", "Viola",
        "Alex", "Luke", "Falke", "Rolento", "Charlie Nash", "Lucia Morgan",
        "Kurtis Stryker", "Eliza",
    ),
    "Black": (
        "Boobie Ike", "Bae-Luxe", "Roxy Rashad",
        "Blade", "Bishop", "Falcon", "Nick Fury", "Luke Cage", "Spectrum", "Krystalin",
        "Photon (Monica Rambeau)", "Makkari", "Rage (Marvel)", "Black Mamba", "Okoye",
        "Shuri", "Misty Knight", "Black Panther", "War Machine", "Night Thrasher",
        "Spider-Punk", "Deadshot", "Bloodsport", "John Stewart", "Cyborg",
        "Static Shock", "Vixen", "Bumblebee (DC)", "Thunder (Anissa Pierce)", "Nubia",
        "Black Manta", "Mace Windu", "Finn", "Lando Calrissian", "Saw Gerrera",
        "Barret Wallace", "Kimberly Jackson", "Jax Briggs", "Lisa Hamilton", "Zack",
        "Leroy Smith", "Uhura", "Geordi La Forge", "A-Train", "Mother's Milk",
        "Sister Sage", "Lana Kane", "Frozone", "Sir Hammerlock", "Maine",
        "Morpheus (The Matrix)", "Tiana", "Dr. Facilier", "Ruby Rhod", "Michonne",
        "Candyman", "B.A. Baracus", "Twintelle", "Calypso (Tia Dalma)", "Pegasus",
        "Carl Johnson", "Balrog", "Jacqui Briggs", "Raven (Tekken)", "Steel",
        "Mister Terrific", "Jo Mullein", "Prowler", "Cloak", "Ironheart", "Heimdall",
    ),
    "Black British": ("Dudley",),
    "Chilean": ("Isla",),
    "Puerto Rican": ("Lucia Caminos",),
    "Black Scottish": ("Demoman (Team Fortress 2)",),
    "Afro-Latino": ("Miles Morales",),
    "Afro-Caribbean": ("Rena Rouge",),
    "Kenyan": ("Storm", "Elena"),
    "Nigerian": ("Doomfist",),
    "Ghanaian": ("Kwame",),
    "Moroccan": ("Carapace",),
    "Egyptian": ("Black Adam", "Ana"),
    "Arab": ("Ra's al Ghul", "Talia al Ghul", "Jasmine", "Aladdin", "Jafar"),
    "Pakistani": ("Ms. Marvel (Kamala Khan)",),
    "Indian": ("Dhalsim", "Symmetra", "Captain Nemo", "Ilia"),
    "Thai": ("Sagat", "Sadira", "Gi"),
    "Vietnamese": ("Cheshire", "King Monkey"),
    "Southeast Asian": (
        "Raya",
        "Luong",
    ),
    "Filipino": (
        "Darna",
        "Talim",
    ),
    "East Asian": (
        "Azula", "Zuko", "Iroh", "Toph Beifong", "Ty Lee", "Mai (Avatar)", "Suki",
        "Aang", "Asami Sato", "Mikasa Ackerman", "Kim Kitsuragi",
        "Li Mei",
    ),
    "Eurasian": ("Ladybug", "Rose Wilson", "Cassandra Cain", "Faith Connors"),
    "Singaporean": ("Faye Valentine",),
    "Chinese": (
        "Jubilee", "Lady Shiva", "Chun-Li", "AKI", "F.A.N.G", "Liu Kang", "Kung Lao",
        "Sub-Zero", "Shang Tsung", "Lei Fang", "Jann Lee", "Ling Xiaoyu", "Xianghua",
        "Kilik", "Li Long", "Pai Chan", "Amy Wong", "Maomao", "Revy",
        "Lu Bu", "Hsien-Ko",
        "Jamie", "Yun", "Shun'ei",
    ),
    "Korean": ("Grace Choi", "Juri Han", "Hwoarang", "Seong Mi-na", "Kim Wu",
               "Go Go Tomago", "Song So Mi"),
    "Japanese": (
        "Gyomei Himejima", "Sunfire (Exiles)", "Nico Minoru", "Katana", "Shredder", "Karai",
        "Storm Shadow", "Ryu", "Akuma", "Sakura Kasugano", "E. Honda", "Rainbow Mika",
        "Maki Genryusai", "Ibuki", "Karin Kanzuki", "Scorpion", "Kenshi", "Kasumi",
        "Honoka", "Ayane", "Nyotengu", "Kokoro", "Momiji", "Ryu Hayabusa", "Hayate",
        "Mai Shiranui", "Kyo Kusanagi", "Iori Yagami", "Athena Asamiya",
        "Benimaru Nikaido", "Chizuru Kagura", "Jin Kazama", "Kazuya Mishima",
        "Heihachi Mishima", "Asuka Kazama", "Jun Kazama", "Kunimitsu", "Taki",
        "Heishiro Mitsurugi", "Maxi", "Haohmaru", "Hisako", "Hanzo", "Kiriko", "Ryuko",
        "O-Ren Ishii", "Gogo Yubari", "Hiro Hamada", "Kabuki", "Samurai Jack",
        "Fujiko Mine", "Goemon Ishikawa XIII", "Rin Tohsaka", "Tamamo no Mae",
        "Misato Katsuragi", "Shinji Ikari", "Asuna Yuuki", "Kirito", "Sinon",
        "Akeno Himejima", "Issei Hyoudou", "Denji", "Aki Hayakawa", "Himeno", "Makima",
        "Jotaro Kujo", "Noriaki Kakyoin", "Josuke Higashikata", "Reimu Hakurei",
        "Princess Mononoke", "Kaguya", "Nanoha Takamachi", "Wild Tiger",
        "Origami Tobiichi", "Miku Izayoi", "Shido Itsuka", "Kotori Itsuka",
        "Kurumi Tokisaki",
        "Aoi Todo", "Guy", "Yuri Sakazaki", "Hotaru Futaba", "Natsu", "Peni Parker",
        "Lady Deathstrike",
    ),
    "Ainu": ("Nakoruru", "Asirpa"),
    "Maori": ("Boba Fett", "Jango Fett"),
    "Hawaiian": ("Nani Pelekai", "Lilo"),
    "Polynesian": ("Moana", "Maui"),
    "Inuit": ("Katara", "Sokka", "Korra"),
    "Native American": ("Dawnstar", "Nightwolf"),
    "Indigenous Mexican": (
        "Chel", "Tzekel-Kan",
        "T. Hawk",
    ),
    "Indigenous Brazilian": ("Ma-Ti",),
    "Mexican": ("Lily", "Sombra", "King", "Blue Beetle (Jaime Reyes)",
                "Ghost Rider (Robbie Reyes)"),
    "Colombian": ("Mirabel Madrigal", "Luisa Madrigal", "Isabela Madrigal",
                  "Bruno Madrigal"),
    "Peruvian": ("Kuzco", "Kronk"),
    "Brazilian": ("Laura Matsuda", "Lucio", "Christie Monteiro", "Michiko Malandro"),
    "Latina": ("America Chavez", "Jessica Cruz", "Vasquez", "Honey Lemon",
               "Carmen Sandiego", "Dora the Explorer", "Judy Alvarez"),
    "Latino": ("Kyle Rayner", "Bane", "Reaper", "Cassian Andor", "Poe Dameron",
               "David Martinez",
        "Spider-Man 2099",
    ),
    "Romani": ("Esmeralda",),
    "Greek": ("Wonder Woman", "Hippolyta", "Donna Troy", "Sophitia Alexandra",
              "Cassandra Alexandra", "Kassandra"),
    "Italian": ("Huntress", "Marisa", "Rose (Street Fighter)", "Voldo", "Mario",
                "Luigi", "Ezio Auditore", "Rocky Balboa", "Asia Argento",
        "Tommy Vercetti", "Claudio Serafino",
    ),
    "Portuguese": ("Ratcatcher 2",),
    "Spanish": ("Wednesday Addams", "Gomez Addams", "Vega", "Cervantes de Leon",
                "Tulio", "Miguel"),
    "French": ("Manon", "Helena Douglas", "King (The King of Fighters)", "Shermie",
               "Ash Crimson", "Spy (Team Fortress 2)", "Fleur Delacour",
               "Jeanne d'Arc (Fate)", "Asterix", "Obelix",
        "Raphael Sorel", "Amy Sorel",
    ),
    "English": (
        "Captain Carter", "Peggy Carter", "Spider-Woman", "John Constantine",
        "Jenny Sparks", "Cammy White", "Christie (Dead or Alive)", "Eliot",
        "Ivy Valentine", "Tracer", "Lara Croft", "Joanna Dark", "Evie Frye",
        "Billy Butcher", "Monkey Fist", "Saber", "Seras Victoria", "Jonathan Joestar",
        "Dio Brando", "Joseph Joestar", "Lisa Lisa", "Robin Hood", "King Arthur",
        "Merlin", "V (V for Vendetta)", "Jack the Ripper (Record of Ragnarok)",
        "Integra Hellsing",
        "Billy Kane", "Elsa Bloodstone", "Captain Britain",
    ),
    "Irish": ("Banshee", "Nina Williams", "Anna Williams", "Moira", "Scathach"),
    "Scottish": ("Duff Killigan", "Minerva McGonagall"),
    "German": ("Siegfried Schtauffen", "Medic (Team Fortress 2)", "Reinhardt",
               "Rugal Bernstein",
        "Hilde",
    ),
    "Swiss": ("Mercy",),
    "Norwegian": ("Ice",),
    "Swedish": ("Marie Rose", "Brigitte", "Torbjorn"),
    "Hungarian": ("Viper",),
    "Romanian": ("Dracula", "Alucard (Hellsing)"),
    "Russian": (
        "Black Widow", "Yelena Belova", "White Widow", "Magik", "Kraven the Hunter",
        "Zangief", "Bayman", "Zarya", "Heavy (Team Fortress 2)", "Balalaika",
        "Katya Kazanova", "Linka", "Baba Yaga", "Natalia Kassle", "Reze",
        "Yuri",
        "Kolin", "Decapre", "Sergei Dragunov", "Red Guardian",
    ),
    "Australian": ("Captain Boomerang", "Kano", "Junkrat", "Junker Queen",
                   "Sniper (Team Fortress 2)", "Mad Max", "Tank Girl",
                   "Miranda Lawson"),
}

#: name -> ethnicity ("" states nothing), for the characters named above.
COSPLAY_ETHNICITIES: dict[str, str] = {
    name: group for group, names in ETHNICITY_GROUPS.items() for name in names
}

#: franchise -> the ethnicity its fair-skinned cast shares.
FRANCHISE_ETHNICITY: dict[str, str] = {
    franchise: group for group, names in FRANCHISE_GROUPS.items() for franchise in names
}


def canon_ethnicity(name: str, franchise: str, skin_tone: str | None) -> str:
    """The ethnicity to state for ``name``, or ``""`` for none."""
    if name in COSPLAY_ETHNICITIES:
        return COSPLAY_ETHNICITIES[name]
    return FRANCHISE_ETHNICITY.get(franchise, "") if skin_tone in FAIR_TONES else ""
