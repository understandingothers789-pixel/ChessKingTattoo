-- Chess Quote Rotation V5.35 / 144 Quote Edition
-- Original V5.19 library: 60 fictional + 60 named quotes (120 total).
-- V5.34 Revision 1 addition: 12 fictional + 12 named quotes (24 total).
-- Strict fictional -> named alternation; all 72 pairs rotate before repeating.
-- Recording/streaming randomly starts on a fictional saying, avoiding consecutive repeated openers.
-- Each real author cycles through their biography facts by ACTUAL appearances only.
-- Texts, attributions, and old and new biographical facts preserved verbatim.
-- Compatible with the existing V5.33 scene collection; makes no board, camera, or graphics changes.
-- Remove other chess quote Lua scripts in OBS > Tools > Scripts to avoid conflicts.

obs = obslua
local VERSION = "5.35"
local TARGET_TEXT = "T / 03 big headline"
local TARGET_BYLINE = "QUOTE / speaker attribution"
local TARGET_FACT = "QUOTE / real-person biography"
local QUOTE_GROUP = "◇ 03 CORNER  |  DESIGN ELEMENTS / LOCKED"
local SCENES = {
  ["03A | CHESS.COM — PLAY / SYMMETRIC"] = true,
  ["03B | CHESS.COM — PUZZLES / SYMMETRIC"] = true,
  ["03C | LICHESS — PLAY / SYMMETRIC"] = true,
  ["03D | LICHESS — PUZZLES / SYMMETRIC"] = true,
}
-- Quotes are stored without surrounding quotation marks.
-- Exactly ONE em dash is inserted before every displayed attribution.

local SAYINGS = {
  -- 60 original fictional chess sayings (V5.19)
  {id=46, text="Every pawn move creates a future you cannot undo.", byline="A pawn who played g4 and immediately missed g3"},
  {id=98, text="The clock is part of the position.", byline="A blitz player with 0.3 seconds left"},
  {id=59, text="An outpost isn't automatically a good square. Your knight still needs a job.", byline="A knight who got promoted but has no actual duties"},
  {id=55, text="When one of your pieces is cramped, stop making empty threats with the others and give it room.", byline="A bishop asking if anyone plans to move these pawns"},
  {id=81, text="Keep the tension when releasing it helps the opponent.", byline="A pawn that isn't capturing anything until the rooks show up"},
  {id=69, text="If the combination ends badly, it's not a combination.", byline="A bishop whose brilliant combination was apparently minus 4.7"},
  {id=74, text="Your opponent isn't required to cooperate with your brilliant idea.", byline="A bishop who sacrificed itself and got completely ignored"},
  {id=51, text="Not every active move improves your position.", byline="A rook who reached the seventh rank and found nothing to attack"},
  {id=82, text="Before opening a file, check whose rook gets invited.", byline="A pawn who opened the file and found an enemy rook waiting"},
  {id=87, text="Don't open the center while your king is still looking for shelter.", byline="A king looking down on his phone in a busy crosswalk"},
  {id=66, text="Calculate your opponent's best reply, not your favorite reply.", byline="A player whose calculation ended with 'they'll probably take'"},
  {id=60, text="When pieces coordinate, even ordinary moves become unpleasant.", byline="A bishop who stopped freelancing and joined the team"},
  {id=88, text="A pawn sacrifice is good only if you know what you bought.", byline="A pawn sacrificed for 'the initiative,' whatever that means"},
  {id=95, text="Your king isn't a spectator once the queens disappear.", byline="A king who found out the endgame requires walking"},
  {id=76, text="Winning material can lose the game if it opens the wrong lines.", byline="A queen caught shopping for the b2 pawn"},
  {id=94, text="Never trade into an endgame you haven't evaluated.", byline="A rook who thought equal material meant an equal endgame"},
  {id=63, text="The purpose of a maneuver is to improve your position, not just relocate a piece to an advanced square.", byline="A knight with frequent-flyer miles"},
  {id=50, text="A good plan still works when your opponent finds the best response.", byline="A bishop whose entire plan was 'hope they don't see it'"},
  {id=72, text="The move that ruins your plan deserves the most attention.", byline="A variation you skipped"},
  {id=73, text="When all the checks look wrong, try a move that isn't check.", byline="A disappointed queen"},
  {id=68, text="The hardest move to find is often the quiet one.", byline="A queen who can't believe a pawn move was best"},
  {id=99, text="Study the move where the game changed, not only where you blundered.", byline="A player who analyzed only the final blunder"},
  {id=100, text="Sometimes the right improvement is simply to stop making the same mistake.", byline="A king who blamed the first back-rank mate on luck, and the next two on lag"},
  {id=80, text="A pawn break is only as good as the pieces waiting behind it.", byline="A pawn who pushed before the rooks were ready"},
  {id=70, text="Don't stop calculating at the first recapture.", byline="A rook whose calculation ended with 'then they take back'"},
  {id=97, text="Sometimes one well-placed knight can hold up an entire army.", byline="A knight who's been on d6 so long it's getting mail there"},
  {id=93, text="Active defense gives the opponent a problem to solve.", byline="A rook who calls counterattacking a coping mechanism"},
  {id=91, text="Defending is easier when you know what your opponent actually threatens.", byline="A king who spent six moves hiding from an imaginary threat"},
  {id=67, text="The move order matters. Ask anyone who found the right tactic a move late.", byline="A very embarrassed knight"},
  {id=84, text="Sometimes the threat of promotion ties down more pieces than the pawn is worth.", byline="A pawn who has somehow become the opponent's full-time job"},
  {id=96, text="In the endgame, a single tempo can be worth more than a pawn.", byline="A pawn who just learned why zugzwang is unpleasant"},
  {id=54, text="If the enemy has no counterplay, don't give them some.", byline="A very cautious king"},
  {id=53, text="Before attacking, ask which defender is holding everything together.", byline="A rook holding the whole position together on minimum wage"},
  {id=85, text="The square a pawn leaves behind may matter more than where it lands.", byline="A knight already measuring the hole left by ...g6"},
  {id=78, text="The final position matters more than the fireworks that got you there.", byline="A queen whose flashy combination ended in a perpetual check"},
  {id=77, text="A quiet move can be the loudest threat on the board.", byline="A knight at the crime scene"},
  {id=52, text="The pieces don't need to move fast. They need to move together.", byline="A bishop waiting for the knight to finish its third lap"},
  {id=47, text="The best square for a piece isn't always the furthest forward.", byline="A knight who took the scenic route"},
  {id=57, text="Control the square before dreaming about occupying it.", byline="The sicilian d5 outpost square that was filled with a white pawn after knight exchanges"},
  {id=64, text="Your worst piece is often the clue to your next move.", byline="A black bishop who hasn't left c8"},
  {id=48, text="A weakness only matters if you can exploit it.", byline="A rook staring at a closed file"},
  {id=71, text="A forcing move isn't necessarily a good move.", byline="A check that accomplished nothing"},
  {id=58, text="Sometimes your best move is to make their best move impossible.", byline="The Department of Prophylaxis"},
  {id=61, text="The initiative is a question your opponent has to answer.", byline="A queen who asks difficult questions"},
  {id=62, text="The strongest attack can begin with an exchange.", byline="A rook whose master plan started with 'can we trade that knight?'"},
  {id=75, text="Most tactical disasters begin with an overlooked defender.", byline="A d8 queen defending an f6 knight and a5 bishop on two opposite wings of the board"},
  {id=79, text="Checks, captures, and threats are candidates, not commandments.", byline="A player who found a quiet move after exhausting every capture"},
  {id=86, text="A defender doing two jobs is often one tactic away from failing at both.", byline="A knight defending the rook and preventing mate without a lunch break"},
  {id=89, text="When the position changes, your old plan expires.", byline="A regretful bishop that did not trade for a knight once the position became closed."},
  {id=49, text="The threat is stronger than its execution.", byline="A queen enjoying the suspense"},
  {id=65, text="Good moves improve the position; great moves improve your options.", byline="A flexible rook"},
  {id=56, text="Don't hurry to fix a weakness the opponent can't exploit.", byline="A king who thinks every isolated pawn requires an emergency meeting"},
  {id=83, text="Every pawn advance leaves something behind.", byline="A pawn who played c4 and forgot what c3 used to defend"},
  {id=90, text="An extra pawn doesn't help much if you can't make it useful.", byline="A pawn who's been an extra pawn for thirty moves"},
  {id=92, text="Sometimes the safest square for your king is in the middle of the action.", byline="A king who spent thirty moves hiding and now wants to lead the attack"},
  {id=111, text="A rook on an open file still needs an entry square.", byline="A rook with an open file and nowhere useful to go"},
  {id=113, text="A pin isn't powerful just because the bishop looks impressive.", byline="A bishop pinning a knight that nobody needs to move"},
  {id=115, text="The bishop pair is only an advantage when the bishops have room to work.", byline="A bishop pair currently employed as pawn supervisors"},
  {id=117, text="A loose piece can turn an ordinary move into a tactical disaster.", byline="A knight who realized it was undefended one move too late"},
  {id=119, text="A pawn majority is a plan, not a trophy.", byline="A pawn majority that looks impressive on paper but accomplishes nothing"},
  -- 12 additional fictional chess sayings (V5.34 Revision 1)
  {id=1, text="If your queen has moved four times and your knights haven't moved once, you're probably doing something wrong.", byline="A queen who thought the opening was a sightseeing tour"},
  {id=3, text="A pin is only as strong as the piece standing behind it.", byline="A bishop whose brilliant pin disappeared when the king castled"},
  {id=5, text="A pawn majority is potential. A passed pawn is a problem.", byline="Three queenside pawns arguing over who gets promoted"},
  {id=7, text="A fork isn't winning until you've checked what both targets can do.", byline="A knight who forked two rooks and got checkmated"},
  {id=9, text="The bishop pair loves open positions. Closed ones are a different story.", byline="Two bishops trapped behind their own pawn chain"},
  {id=11, text="In a pawn ending, one square can matter more than one pawn.", byline="A king who learned about opposition one move too late"},
  {id=13, text="Sometimes becoming a knight is better than becoming a queen.", byline="A pawn whose underpromotion delivered checkmate"},
  {id=15, text="Before celebrating your extra queen, make sure your opponent can still move.", byline="A queen who accidentally turned a win into a draw"},
  {id=17, text="A weakness in the endgame can be a weapon in the middlegame.", byline="An isolated d-pawn with two very different performance reviews"},
  {id=19, text="An extra bishop doesn't guarantee victory if it controls the wrong squares.", byline="A bishop staring helplessly at the wrong-colored promotion corner"},
  {id=21, text="Two weaknesses can be harder to defend than one powerful attack.", byline="A rook making the enemy king defend both sides of the board"},
  {id=23, text="An opening trap isn't an opening plan.", byline="A player who memorized 17 moves and forgot how to develop"},
}

local NAMED = {
  -- 60 original named chess quotations (V5.19)
  {id=1, text="Having preferences means having weaknesses.", byline="Magnus Carlsen"},
  {id=2, text="Without the element of enjoyment, it is not worth trying to excel at anything.", byline="Magnus Carlsen"},
  {id=3, text="It doesn’t matter how many good moves you make as long as you make one really bad one.", byline="Magnus Carlsen"},
  {id=4, text="The highest art of the chess player lies in not allowing your opponent to show you what he can do.", byline="Garry Kasparov"},
  {id=5, text="Chess is mental torture.", byline="Garry Kasparov"},
  {id=6, text="I don't believe in psychology. I believe in good moves.", byline="Bobby Fischer"},
  {id=7, text="Blitz chess kills your ideas.", byline="Bobby Fischer"},
  {id=8, text="1. e4 is the best, by test!", byline="Bobby Fischer"},
  {id=9, text="I realized a simple truth: not only was I worried, but so was my opponent.", byline="Mikhail Tal"},
  {id=10, text="There are two types of sacrifices: correct ones, and mine.", byline="Mikhail Tal"},
  {id=11, text="To improve your game, you must study the endgame before anything else.", byline="José Raúl Capablanca"},
  {id=12, text="A book cannot by itself teach how to play. It can only serve as a guide, and the rest must be learned by experience.", byline="José Raúl Capablanca"},
  {id=13, text="It is dangerous to maintain equality at the cost of placing the pieces passively.", byline="Anatoly Karpov"},
  {id=14, text="Chess is everything: art, science, and sport.", byline="Anatoly Karpov"},
  {id=15, text="Chess is a constant struggle between my desire not to lose and my desire not to think.", byline="Jan Gustafsson"},
  {id=16, text="Confidence is very important—even pretending to be confident.", byline="Viswanathan Anand"},
  {id=17, text="The laws of chess do not permit a free choice: you have to move whether you like it or not.", byline="Emanuel Lasker"},
  {id=18, text="Chess, to me, is not a game but an art.", byline="Alexander Alekhine"},
  {id=19, text="Chess, above all, teaches you to be objective.", byline="Alexander Alekhine"},
  {id=20, text="The King should be considered a powerful piece for both attacking and defending.", byline="Wilhelm Steinitz"},
  {id=21, text="Strategy requires thinking, while tactics require keen observation.", byline="Max Euwe"},
  {id=22, text="Despite the development of chess theory, much remains secret and unexplored in the game.", byline="Vasily Smyslov"},
  {id=23, text="The best indicator of a chess player's form is their ability to sense the climax of the game.", byline="Boris Spassky"},
  {id=24, text="I believe in logical and correct play.", byline="Tigran Petrosian"},
  {id=25, text="Chess cannot be taught. Chess can only be learned.", byline="Mikhail Botvinnik"},
  {id=26, text="Chess is not only a game of pieces but also of people – psychology matters.", byline="Mikhail Botvinnik"},
  {id=27, text="The stronger the challenge, the more effort you need to put in, the sweeter the outcome is.", byline="Gukesh Dommaraju"},
  {id=28, text="If you see that you cannot win, do everything in your power to resist.", byline="Ding Liren"},
  {id=29, text="It's more important to learn to appreciate the subtle maneuvers than the flashy queen sacrifices.", byline="Daniel Naroditsky"},
  {id=30, text="You don't work on what you can't control, you just work on yourself.", byline="Daniel Naroditsky"},
  {id=31, text="While it is certainly unpleasant to lose, it is the only way to improve.", byline="Daniel Naroditsky"},
  {id=32, text="I think studying 10 hours a day is nonsense.", byline="Hikaru Nakamura"},
  {id=33, text="Probably the one thing that's changed for everyone, including myself, is that we're a little bit less materialistic now.", byline="Hikaru Nakamura"},
  {id=34, text="If you can keep their curiosity, they can improve extremely fast.", byline="Judit Polgár"},
  {id=35, text="You need one or two people who believe in you.", byline="Judit Polgár"},
  {id=36, text="Never play to win a pawn while your development is yet unfinished.", byline="Aron Nimzowitsch"},
  {id=37, text="The mistakes are all there, waiting to be made.", byline="Savielly Tartakower"},
  {id=38, text="I'll only marry a man who doesn't play chess. One chess fanatic in the family is quite enough!", byline="Nona Gaprindashvili"},
  {id=39, text="Win with grace, lose with dignity.", byline="Susan Polgar"},
  {id=40, text="Life is like a chess game. Every decision, just like every move, has consequences. Therefore, decide wisely.", byline="Susan Polgar"},
  {id=41, text="I prefer open positions, but as a professional chess player, I have to be versatile and play all kinds of positions.", byline="Mariya Muzychuk"},
  {id=42, text="No matter how challenging the game gets, I remind myself to stay focused, remain calm, and never give up.", byline="Zhu Chen"},
  {id=43, text="Chess is eminently and emphatically the philosopher's game.", byline="Paul Morphy"},
  {id=44, text="I never felt restrictions or limitations. My parents never taught me that as a girl you should do this or that.", byline="Hou Yifan"},
  {id=45, text="I have no heroes in chess. Maybe that's because I want to become a hero myself.", byline="Alexandra Kosteniuk"},
  {id=46, text="Half the variations which are calculated in a tournament game turn out to be completely superfluous. Unfortunately, no one knows in advance which half.", byline="Jan Timman"},
  {id=47, text="While all artists are not chess players, all chess players are artists.", byline="Marcel Duchamp"},
  {id=48, text="Chess, like love, like music, has the power to make people happy.", byline="Siegbert Tarrasch"},
  {id=49, text="One bad move nullifies forty good ones.", byline="Al Horowitz"},
  {id=50, text="If you are confused in a position, just follow your heart.", byline="Ju Wenjun"},
  {id=51, text="There are two types of battles in chess: one is purely chess, and the other is psychological.", byline="Tan Zhongyi"},
  {id=52, text="Sometimes it's more important to find not the best move in the position, but the move that would lead your opponent to make a mistake.", byline="Alexandra Kosteniuk"},
  {id=53, text="No game was ever won by resigning.", byline="Savielly Tartakower"},
  {id=54, text="I get beaten all the time, of course. The machines are stronger than we are.", byline="Arnold Schwarzenegger"},
  {id=55, text="The game of chess is not merely an idle amusement.", byline="Benjamin Franklin"},
  {id=112, text="But in chess we get a fighting game which is purely intellectual and excludes chance.", byline="Richard Réti"},
  {id=114, text="…our best chance of recovering the balance is to introduce complications.", byline="Vera Menchik"},
  {id=116, text="Once there is the slightest suggestion of combinational possibilities on the board, look for unusual moves.", byline="Alexander Kotov"},
  {id=118, text="Pawn endings are to chess what putting is to golf.", byline="Cecil Purdy"},
  {id=120, text="A bad plan is better than none at all.", byline="Frank Marshall"},
  -- 12 additional named quotations (V5.34 Revision 1)
  {id=2, text="I never read a chess book until I was already a master.", byline="Reuben Fine"},
  {id=4, text="Theoretical endgame positions which a student should know are not many.", byline="Mark Dvoretsky"},
  {id=6, text="Take care in ‘dead drawn’ positions; it only takes a few errors for the position to be ‘dead’ rather than ‘drawn’.", byline="John Nunn"},
  {id=8, text="Of course, to lose to me [rather than draw], you need to play badly for sure!", byline="Alexander Grischuk"},
  {id=10, text="Knowing which pieces you want exchanged is a great help in finding the right moves.", byline="Graham Burgess"},
  {id=12, text="To learn the basic rules, you can do so in 15 minutes. But [mastering chess] is endless.", byline="Judit Polgár"},
  {id=14, text="That's chess! You've got to make some sacrifices!", byline="Ron Weasley (Philosopher's Stone, Book 1, giant chess match)"},
  {id=16, text="Send him, we can afford to lose him.", byline="Harry's chessman (Philosopher's Stone, Book 1)"},
  {id=18, text="No! Don't move! Don't forget, we're still playing.", byline="Harry Potter (Philosopher's Stone, Film 1)"},
  {id=20, text="Chess isn't always competitive. Chess can also be beautiful.", byline="Beth Harmon (The Queen's Gambit)"},
  {id=22, text="In chess, when one is outmatched, the game is over: checkmate.", byline="Spock (Star Trek: The Original Series)"},
  {id=24, text="Amberley excelled at chess—one mark, Watson, of a scheming mind.", byline="Sherlock Holmes (The Adventure of the Retired Colourman)"},
}

local REAL_PERSON_FACTS = {
  ["Magnus Carlsen"] = {
    "Became a grandmaster at just 13",
    "Went 125 consecutive classical games without losing",
    "Became the youngest world No. 1 at just 19",
  },
  ["Garry Kasparov"] = {
    "Famously lost to IBM's Deep Blue",
    "Became the youngest world chess champion in 1985, a record he held for 39 years",
  },
  ["Bobby Fischer"] = {
    "Defeated the Soviet chess establishment",
    "Won the 1963–64 U.S. Championship with a perfect 11–0 score",
    "Won two 1971 Candidates matches by perfect 6–0 scores",
  },
  ["Mikhail Tal"] = {
    "The “Magician from Riga,” famous for outrageous sacrifices",
    "Won the 1988 World Blitz Championship at age 51",
  },
  ["José Raúl Capablanca"] = {
    "Cuban genius nicknamed the “Human Chess Machine”",
    "Learned chess at four by watching his father play",
  },
  ["Anatoly Karpov"] = {
    "Positional mastermind famous for slowly suffocating opponents",
    "Played a 48-game world championship match that ended without a winner",
  },
  ["Jan Gustafsson"] = {
    "German grandmaster known for dry humor and opening expertise",
    "Helped prepare Magnus Carlsen for three world title defenses",
  },
  ["Viswanathan Anand"] = {
    "India's first grandmaster, nicknamed the “Lightning Kid”",
    "Won the 2017 World Rapid Championship at 48, defeating Carlsen along the way",
  },
  ["Emanuel Lasker"] = {
    "Mathematician who held the world chess title for 27 years",
    "Took the world title from Wilhelm Steinitz in 1894",
  },
  ["Alexander Alekhine"] = {
    "Attacking genius who died while still world champion",
    "Played 32 simultaneous chess games blindfolded",
  },
  ["Wilhelm Steinitz"] = {
    "Chess pioneer who revolutionized positional play",
    "Won the first official World Chess Championship in 1886",
  },
  ["Max Euwe"] = {
    "Mathematics teacher who defeated Alekhine for the world title",
    "Later served eight years as president of FIDE",
  },
  ["Vasily Smyslov"] = {
    "World champion who also pursued a career as an opera singer",
    "Won the inaugural World Senior Chess Championship at age 70",
  },
  ["Boris Spassky"] = {
    "Fischer's opponent in the legendary 1972 Cold War showdown",
    "Later became a French citizen and represented France at three Olympiads",
  },
  ["Tigran Petrosian"] = {
    "The “Iron Tigran,” renowned for preventing attacks",
    "Finished 1962 without losing a tournament game",
  },
  ["Mikhail Botvinnik"] = {
    "Electrical engineer who helped pioneer computer chess",
    "Helped train two future champions: Karpov and Kasparov",
  },
  ["Gukesh Dommaraju"] = {
    "Became the youngest undisputed World Chess Champion at 18",
    "Scored 9 out of 10 at the 2024 Olympiad as India won team gold",
  },
  ["Ding Liren"] = {
    "Went 100 consecutive classical games unbeaten",
    "Became China's first world champion in the open championship",
  },
  ["Daniel Naroditsky"] = {
    "Beloved chess educator who made complex positions feel simple",
    "Published his first chess instruction book at just 14",
    "Earned a history degree from Stanford University in 2019",
  },
  ["Hikaru Nakamura"] = {
    "Five-time U.S. champion turned chess-streaming superstar",
    "Broke Fischer's American grandmaster age record in 2003 at 15",
  },
  ["Judit Polgár"] = {
    "Chess legend who defeated 11 world champions",
    "Broke Fischer's youngest-grandmaster record in 1991 at age 15",
    "Became the first woman to reach the world's top 10, climbing to No. 8 in 2004.",
    "Defeated Garry Kasparov in an individual rapid game in 2002.",
  },
  ["Aron Nimzowitsch"] = {
    "Chess rebel whose book My System transformed positional play",
    "The Nimzo-Indian Defense is named after him",
  },
  ["Savielly Tartakower"] = {
    "Witty grandmaster who also fought in World War II",
    "Helped popularize the Orangutan Opening after a Bronx Zoo visit",
  },
  ["Nona Gaprindashvili"] = {
    "First woman awarded the full grandmaster title by FIDE",
    "Shared first place at the strong 1977 Lone Pine tournament",
  },
  ["Susan Polgar"] = {
    "Became the world's highest-rated female player at age 15 in 1984",
    "Was homeschooled alongside her chess-playing sisters Judit and Sofia",
  },
  ["Mariya Muzychuk"] = {
    "Ukrainian champion who won the women's world title in 2015",
    "Her sister Anna is also a grandmaster and world rapid/blitz champion",
  },
  ["Zhu Chen"] = {
    "Chinese-born world champion who later represented Qatar",
    "Won the World Junior Girls Championship twice, in 1994 and 1996",
  },
  ["Paul Morphy"] = {
    "19th-century prodigy who conquered Europe's chess elite",
    "Played his legendary Opera Game during a performance in Paris",
  },
  ["Hou Yifan"] = {
    "Became women's world champion at just 16",
    "Became a university professor at age 26",
  },
  ["Alexandra Kosteniuk"] = {
    "The “Chess Queen” who became a grandmaster at 20",
    "Switched from representing Russia to Switzerland in 2023",
  },
  ["Jan Timman"] = {
    "Dutch grandmaster nicknamed the “Best of the West”",
    "Challenged Karpov for the FIDE world title in 1993",
  },
  ["Marcel Duchamp"] = {
    "Revolutionary artist who devoted much of his life to chess",
    "Represented France at four Chess Olympiads",
  },
  ["Siegbert Tarrasch"] = {
    "Physician and theorist who helped define classical strategy",
    "The Tarrasch Defense against the Queen's Gambit bears his name",
  },
  ["Al Horowitz"] = {
    "American chess master who founded Chess Review magazine",
    "Won or shared the U.S. Open Chess Championship three times",
  },
  ["Ju Wenjun"] = {
    "Chinese champion who successfully defended her world title four times",
    "Preferred playing adults to entering junior tournaments as a child",
  },
  ["Tan Zhongyi"] = {
    "Chinese champion who won the women's world title in 2017",
    "Won the World Under-10 Girls Championship in consecutive years",
  },
  ["Arnold Schwarzenegger"] = {
    "Terminator star, former California governor, and chess enthusiast",
    "Kept chairs labeled 'Winner' and 'Loser' beside his movie-trailer chessboard",
  },
  ["Benjamin Franklin"] = {
    "Founding Father who wrote an essay about chess in 1786",
    "Used chess games to practice Italian, with language homework as the stakes",
  },
  ["Richard Réti"] = {
    "Ended Capablanca's eight-year unbeaten streak in 1924",
    "Played 29 simultaneous blindfold games in 1925",
  },
  ["Vera Menchik"] = {
    "Became the first Women's World Chess Champion in 1927",
    "Won at least 59 consecutive women's world championship games",
  },
  ["Alexander Kotov"] = {
    "Mechanical engineer who worked on wartime armaments",
    "Won the 1952 Interzonal undefeated, scoring 16½/20",
  },
  ["Cecil Purdy"] = {
    "Won the first World Correspondence Chess Championship",
    "Founded a chess magazine he published for nearly four decades",
  },
  ["Frank Marshall"] = {
    "Held the U.S. Chess Championship title for 27 years",
    "Created the famous Marshall Attack in the Ruy Lopez",
  },
  ["Reuben Fine"] = {
    "Defeated world champion Alexander Alekhine twice at AVRO 1938.",
    "Became a psychoanalyst after retiring from competitive chess.",
  },
  ["Mark Dvoretsky"] = {
    "Trained world No. 3 Artur Yusupov and wrote Dvoretsky's Endgame Manual.",
    "Also coached world champions Viswanathan Anand and Veselin Topalov.",
  },
  ["John Nunn"] = {
    "Earned a doctorate in mathematics from Oxford at just 23.",
    "Won the World Chess Solving Championship in 2004, 2007, and 2010.",
  },
  ["Alexander Grischuk"] = {
    "Won the World Blitz Championship in 2006, 2012, and 2015.",
    "Reached the Chess World Cup final in 2011.",
  },
  ["Graham Burgess"] = {
    "Played 510 blitz games over three days in 1994.",
    "Won the 1997 British Chess Federation Book of the Year award.",
  },
}


-- Preserve all typography and animation defaults of V5.19.
local interval_ms = 15000
local fade_in_ms = 700
local fade_out_ms = 700
local fade_in_first = true
local reroll_recording = true
local reroll_streaming = true
local PULSE_MS = 50
local elapsed = 0
local position = 1
local start_pair = 1
local last_start_pair = 0
local current_alpha = -1
local suppress_first_fade = false
local ready = false
local warned = false
local scene_count = -1
local real_person_appearances = {}
local quote_gap_px = 7
local byline_font_size = 40
local fact_font_size = 31
local fact_gap_px = 6
local quote_font_size = 50

local function log(msg)
  obs.script_log(obs.LOG_INFO, "[CHESS QUOTES "..VERSION.."] "..msg)
end
local function position_quote(pos)
  local pair = ((start_pair - 1 + math.floor((pos-1)/2)) % #SAYINGS) + 1
  if pos % 2 == 1 then return SAYINGS[pair], pair end
  return NAMED[pair], pair
end

-- Keep the existing shared overlay group visible in its four chess scenes only.
local function enable_in_scenes()
  local scenes = obs.obs_frontend_get_scenes()
  if scenes == nil then return end
  local found = 0
  for _, scene_source in ipairs(scenes) do
    if SCENES[obs.obs_source_get_name(scene_source)] then
      local scene = obs.obs_scene_from_source(scene_source)
      if scene ~= nil then
        local item = obs.obs_scene_find_source(scene, QUOTE_GROUP)
        if item ~= nil then
          found = found + 1
          if not obs.obs_sceneitem_visible(item) then
            obs.obs_sceneitem_set_visible(item,true)
          end
        end
      end
    end
  end
  obs.source_list_release(scenes)
  if found ~= scene_count then
    log("Found shared quote group in "..tostring(found).."/4 chess scenes")
    scene_count = found
  end
end

-- V5.33 already contains this source. Re-create it inside the SAME group only
-- if an older scene collection does not have it.
local function ensure_fact_source()
  local source = obs.obs_get_source_by_name(QUOTE_GROUP)
  if source == nil then
    log("Missing original group '"..QUOTE_GROUP.."'. Import the existing chess scene collection.")
    return false
  end
  local group = obs.obs_group_from_source(source)
  if group == nil then obs.obs_source_release(source); return false end
  local fact = obs.obs_get_source_by_name(TARGET_FACT)
  if fact == nil then
    local settings = obs.obs_data_create()
    local font = obs.obs_data_create()
    obs.obs_data_set_string(font,"face","Segoe UI")
    obs.obs_data_set_string(font,"style","Bold")
    obs.obs_data_set_int(font,"size",fact_font_size)
    obs.obs_data_set_int(font,"flags",1)
    obs.obs_data_set_obj(settings,"font",font)
    obs.obs_data_release(font)
    obs.obs_data_set_bool(settings,"outline",false)
    obs.obs_data_set_string(settings,"align","left")
    obs.obs_data_set_string(settings,"valign","top")
    obs.obs_data_set_int(settings,"color",0x7CC6EF)
    obs.obs_data_set_int(settings,"opacity",100)
    obs.obs_data_set_bool(settings,"antialiasing",true)
    obs.obs_data_set_string(settings,"text","")
    obs.obs_data_set_bool(settings,"extents",true)
    obs.obs_data_set_bool(settings,"extents_wrap",true)
    obs.obs_data_set_int(settings,"extents_cx",782)
    obs.obs_data_set_int(settings,"extents_cy",140)
    fact = obs.obs_source_create("text_gdiplus",TARGET_FACT,settings,nil)
    obs.obs_data_release(settings)
    if fact == nil then obs.obs_source_release(source); return false end
  end
  local item = obs.obs_scene_find_source(group,TARGET_FACT)
  if item == nil then item = obs.obs_scene_add(group,fact) end
  obs.obs_source_release(fact)
  obs.obs_source_release(source)
  return item ~= nil
end

local function base_text_size(s)
  local n = #s
  if n >= 155 then return 31 end
  if n >= 130 then return 34 end
  if n >= 108 then return 37 end
  if n >= 86 then return 40 end
  if n >= 65 then return 43 end
  return 47
end
local function requested_quote_size(s)
  return math.max(24,math.min(75,math.floor(base_text_size(s)*quote_font_size/47+0.5)))
end
local function update_text_source(name,str,size,opacity)
  local source = obs.obs_get_source_by_name(name)
  if source == nil then
    if not warned then
      obs.script_log(obs.LOG_WARNING,"[CHESS QUOTES "..VERSION.."] Missing text source: "..name)
      warned = true
    end
    return false
  end
  local settings = obs.obs_source_get_settings(source)
  obs.obs_data_set_string(settings,"text",str)
  obs.obs_data_set_int(settings,"opacity",math.floor(opacity+0.5))
  obs.obs_data_set_bool(settings,"extents",true)
  obs.obs_data_set_bool(settings,"extents_wrap",true)
  obs.obs_data_set_int(settings,"extents_cx",782)
  obs.obs_data_set_int(settings,"extents_cy",name==TARGET_TEXT and 275 or (name==TARGET_FACT and 140 or 110))
  local font = obs.obs_data_get_obj(settings,"font")
  if font ~= nil then
    obs.obs_data_set_int(font,"size",size)
    obs.obs_data_set_obj(settings,"font",font)
    obs.obs_data_release(font)
  end
  obs.obs_source_update(source,settings)
  obs.obs_data_release(settings)
  obs.obs_source_release(source)
  return true
end
local function set_alpha(opacity)
  local amount = math.max(0,math.min(100,math.floor(opacity+0.5)))
  if amount==current_alpha then return end
  for _,name in ipairs({TARGET_TEXT,TARGET_BYLINE,TARGET_FACT}) do
    local source = obs.obs_get_source_by_name(name)
    if source ~= nil then
      local settings=obs.obs_source_get_settings(source)
      obs.obs_data_set_int(settings,"opacity",amount)
      obs.obs_source_update(source,settings)
      obs.obs_data_release(settings)
      obs.obs_source_release(source)
    end
  end
  current_alpha = amount
end

-- Original screen-space geometry, unchanged from V5.19.
local QUOTE_X,QUOTE_Y,PANEL_BOTTOM,WRAP_WIDTH=1100,140,430,744
local function word_width(s,font_size)
  local cleaned=s:gsub("[\128-\191]","")
  local units=0
  for i=1,#cleaned do
    local c=cleaned:sub(i,i)
    if c:match("[ilI1|!.,:;'`]") then units=units+0.30
    elseif c:match("[mwMW@%%]") then units=units+0.87
    elseif c=="f" or c=="r" or c=="t" or c=="(" or c==")" or c=="[" or c=="]" or c=="-" then units=units+0.43
    elseif c:match("[A-Z]") then units=units+0.68
    else units=units+0.56 end
  end
  return units*font_size*0.70
end
local function wrapped_lines(s,font_size)
  if not s or s=="" then return 0 end
  local count,used=1,0
  for word in s:gmatch("%S+") do
    local size=word_width(word,font_size)
    local space=used>0 and word_width("n",font_size)*0.6 or 0
    if used>0 and used+space+size>WRAP_WIDTH then
      count,used=count+1,size
    else
      used=used+space+size
    end
  end
  return math.max(1,count)
end
local function speaker_size(s)
  local n=#s
  if n>=93 then return math.max(26,byline_font_size-10) end
  if n>=74 then return math.max(26,byline_font_size-7) end
  if n>=56 then return math.max(26,byline_font_size-4) end
  return byline_font_size
end
local function fit_font_sizes(text,speaker,fact,qsize,ssize,fsize)
  for _=1,110 do
    local qlines=wrapped_lines("“"..text.."”",qsize)
    local slines=wrapped_lines("— "..speaker,ssize)
    local flines=wrapped_lines(fact,fsize)
    local space=quote_gap_px+(flines>0 and fact_gap_px or 0)
    local height=qlines*qsize*1.05+slines*ssize*1.10+flines*fsize*1.14+space
    if height<=PANEL_BOTTOM-100 then break end
    if slines>1 and ssize>26 then ssize=ssize-1
    elseif qsize>24 and (qlines*qsize>=flines*fsize or fsize<=19) then qsize=qsize-1
    elseif fsize>19 and flines>0 then fsize=fsize-1
    elseif ssize>26 then ssize=ssize-1
    elseif qsize>24 then qsize=qsize-1
    else break end
  end
  return qsize,ssize,fsize
end
local function update_pair_positions(text,speaker,fact,qsize,ssize,fsize)
  local qheight=wrapped_lines("“"..text.."”",qsize)*qsize*1.05
  local sheight=wrapped_lines("— "..speaker,ssize)*ssize*1.10
  local fheight=wrapped_lines(fact,fsize)*fsize*1.14
  local gap=fheight>0 and fact_gap_px or 0
  local allheight=qheight+quote_gap_px+sheight+gap+fheight
  local quote_y=math.max(85,math.floor(QUOTE_Y-math.max(0,QUOTE_Y+allheight-PANEL_BOTTOM)))
  local speaker_y=math.floor(quote_y+qheight+quote_gap_px+0.5)
  local fact_y=math.floor(speaker_y+sheight+gap+0.5)
  local source=obs.obs_get_source_by_name(QUOTE_GROUP)
  if source==nil then return end
  local group=obs.obs_group_from_source(source)
  if group~=nil then
    for _,entry in ipairs({{TARGET_TEXT,quote_y},{TARGET_BYLINE,speaker_y},{TARGET_FACT,fact_y}}) do
      local item=obs.obs_scene_find_source(group,entry[1])
      if item~=nil then
        local p=obs.vec2(); p.x=QUOTE_X; p.y=entry[2]
        obs.obs_sceneitem_set_pos(item,p)
      end
    end
  end
  obs.obs_source_release(source)
end

local function show_current(opacity)
  ensure_fact_source()
  enable_in_scenes()
  local q,pair=position_quote(position)
  local is_named=(position%2==0)
  local fact,variant="",0
  if is_named then
    local variants=REAL_PERSON_FACTS[q.byline]
    if variants then
      local seen=real_person_appearances[q.byline] or 1
      variant=((seen-1)%#variants)+1
      fact=variants[variant] or ""
    end
  end
  local qsize,ssize,fsize=fit_font_sizes(
    q.text,q.byline,fact,
    requested_quote_size(q.text),speaker_size(q.byline),fact_font_size)
  local good1=update_text_source(TARGET_TEXT,"“"..q.text.."”",qsize,opacity)
  local good2=update_text_source(TARGET_BYLINE,"— "..q.byline,ssize,opacity)
  local good3=update_text_source(TARGET_FACT,fact,fsize,opacity)
  update_pair_positions(q.text,q.byline,fact,qsize,ssize,fsize)
  current_alpha=-1
  set_alpha(opacity)
  if good1 and good2 and good3 then warned=false end
  log("Slot "..position.."/144; pair "..pair.."; "..(is_named and "named" or "original").."; ID "..q.id.."; "..q.byline..(variant>0 and ("; bio "..variant) or ""))
end

local function random_begin(why)
  local p=math.random(1,#SAYINGS)
  if p==last_start_pair and #SAYINGS>1 then p=(p%#SAYINGS)+1 end
  last_start_pair=p
  start_pair=p
  position=1
  elapsed=0
  current_alpha=-1
  suppress_first_fade=not fade_in_first
  show_current((fade_in_first and fade_in_ms>0) and 0 or 100)
  log("Random original saying opener: "..tostring(why))
end
local function pulse()
  if not ready then return end
  elapsed=elapsed+PULSE_MS
  if elapsed>=interval_ms then
    elapsed=elapsed-interval_ms
    position=(position % (#SAYINGS*2))+1
    suppress_first_fade=false
    -- Only an actual newly displayed real person advances their A/B fact.
    if position%2==0 then
      local current=position_quote(position)
      local person=current.byline
      if REAL_PERSON_FACTS[person] then
        real_person_appearances[person]=(real_person_appearances[person] or 0)+1
      end
    end
    show_current(fade_in_ms>0 and 0 or 100)
  end
  local alpha=100
  if elapsed<fade_in_ms and fade_in_ms>0 and not suppress_first_fade then
    alpha=math.floor(100*elapsed/fade_in_ms)
  elseif elapsed>interval_ms-fade_out_ms and fade_out_ms>0 then
    alpha=math.floor(100*(interval_ms-elapsed)/fade_out_ms)
  end
  set_alpha(alpha)
end

function script_description()
  return "<h3>Chess Quote Rotation V5.35 — 144 Quotes</h3>"..
    "<p>72 fictional sayings and 72 named quotations, in strict alternation. "..
    "Random original saying first on recording or streaming start. Real-person "..
    "biography facts cycle by actual appearance, not property refresh.</p>"..
    "<p>Uses your existing V5.33 OBS scene collection, its text sources, "..
    "graphics, boards and camera positions. Adds no background or images.</p>"
end
function script_properties()
  local p=obs.obs_properties_create()
  obs.obs_properties_add_int_slider(p,"interval_s","Seconds per quote",8,120,1)
  obs.obs_properties_add_int_slider(p,"fade_in_ms","Fade-in duration (milliseconds)",0,3000,50)
  obs.obs_properties_add_int_slider(p,"fade_out_ms","Fade-out duration (milliseconds)",0,3000,50)
  obs.obs_properties_add_bool(p,"fade_in_first","Fade in the first quote, too")
  obs.obs_properties_add_int_slider(p,"quote_font_size","Quote text font size",28,66,1)
  obs.obs_properties_add_int_slider(p,"byline_font_size","Attribution font size",28,62,1)
  obs.obs_properties_add_int_slider(p,"fact_font_size","Biography font size",18,40,1)
  obs.obs_properties_add_int_slider(p,"quote_gap_px","Quote-to-attribution gap (px)",0,35,1)
  obs.obs_properties_add_int_slider(p,"fact_gap_px","Attribution-to-biography gap (px)",0,30,1)
  obs.obs_properties_add_bool(p,"reroll_recording","Random opener when recording starts")
  obs.obs_properties_add_bool(p,"reroll_streaming","Random opener when streaming starts")
  obs.obs_properties_add_button(p,"new_opening","Choose another original saying now",function(props,prop)
    random_begin("manual button")
    return true
  end)
  return p
end
function script_defaults(settings)
  obs.obs_data_set_default_int(settings,"interval_s",15)
  obs.obs_data_set_default_int(settings,"fade_in_ms",700)
  obs.obs_data_set_default_int(settings,"fade_out_ms",700)
  obs.obs_data_set_default_bool(settings,"fade_in_first",true)
  obs.obs_data_set_default_int(settings,"quote_font_size",50)
  obs.obs_data_set_default_int(settings,"byline_font_size",40)
  obs.obs_data_set_default_int(settings,"fact_font_size",31)
  obs.obs_data_set_default_int(settings,"quote_gap_px",7)
  obs.obs_data_set_default_int(settings,"fact_gap_px",6)
  obs.obs_data_set_default_bool(settings,"reroll_recording",true)
  obs.obs_data_set_default_bool(settings,"reroll_streaming",true)
end
function script_update(settings)
  local old_gap,old_byline,old_quote,old_fact,old_fact_gap=
    quote_gap_px,byline_font_size,quote_font_size,fact_font_size,fact_gap_px
  interval_ms=math.max(8000,obs.obs_data_get_int(settings,"interval_s")*1000)
  fade_in_ms=math.max(0,math.min(3000,obs.obs_data_get_int(settings,"fade_in_ms")))
  fade_out_ms=math.max(0,math.min(3000,obs.obs_data_get_int(settings,"fade_out_ms")))
  fade_in_first=obs.obs_data_get_bool(settings,"fade_in_first")
  if fade_in_ms+fade_out_ms>interval_ms then
    local k=interval_ms/(fade_in_ms+fade_out_ms)
    fade_in_ms=math.floor(fade_in_ms*k)
    fade_out_ms=math.floor(fade_out_ms*k)
  end
  quote_font_size=math.max(28,math.min(66,obs.obs_data_get_int(settings,"quote_font_size")))
  byline_font_size=math.max(28,math.min(62,obs.obs_data_get_int(settings,"byline_font_size")))
  fact_font_size=math.max(18,math.min(40,obs.obs_data_get_int(settings,"fact_font_size")))
  quote_gap_px=math.max(0,math.min(35,obs.obs_data_get_int(settings,"quote_gap_px")))
  fact_gap_px=math.max(0,math.min(30,obs.obs_data_get_int(settings,"fact_gap_px")))
  reroll_recording=obs.obs_data_get_bool(settings,"reroll_recording")
  reroll_streaming=obs.obs_data_get_bool(settings,"reroll_streaming")
  if ready and (old_gap~=quote_gap_px or old_byline~=byline_font_size or
     old_quote~=quote_font_size or old_fact~=fact_font_size or old_fact_gap~=fact_gap_px) then
    show_current(math.max(0,current_alpha))
  end
end
function frontend_event(ev)
  if ev==obs.OBS_FRONTEND_EVENT_RECORDING_STARTED and reroll_recording then
    random_begin("recording started")
  elseif ev==obs.OBS_FRONTEND_EVENT_STREAMING_STARTED and reroll_streaming then
    random_begin("stream started")
  elseif ev==obs.OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGED then
    enable_in_scenes()
    show_current(100)
  end
end
function script_load(settings)
  math.randomseed(os.time())
  math.random(); math.random(); math.random()
  obs.obs_frontend_add_event_callback(frontend_event)
  ready=true
  ensure_fact_source()
  random_begin("script loaded")
  obs.timer_add(pulse,PULSE_MS)
  log("Loaded 72 fictional sayings and 72 named quotes (144 total)")
end
function script_unload()
  ready=false
  obs.timer_remove(pulse)
  log("Unloaded")
end
