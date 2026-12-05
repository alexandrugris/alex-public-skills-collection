FROM THE TRENCHES · MANAGEMENT · 2026-11-27

# AI turns managers into editors and connectors

Two essays on November 24, 2026 drew my attention.

Ben Thompson wrote in [*The Individual Exception*](https://stratechery.com/2026/the-individual-exception/) that he built alone, in four days with AI agents, a studio control service, several iOS apps, a 3D-printed rig, a KVM client ([`duo-desktop`](https://github.com/Stratechery/duo-desktop)), and a task router across three machines. On the same day in [*The Test for AI Superintelligence*](https://www.thefp.com/p/ross-douthat-test-ai-superintelligence), Ross Douthat noted that markets shrugged at a Friday AI math proof, then added $2.5 trillion across tech stocks on Monday when Jensen Huang returned to Nvidia. Douthat's benchmark: call a model superhuman once Nvidia's board gains more by replacing Huang with an AI CEO.

Most Silicon Valley commentary draws one predictable lesson from those two pieces: AI replaces middle management, flattens org charts, and pushes total visibility and control to one top leader.

I think that orthodoxy misses why companies keep humans at all. If you use AI only to widen spans of control and tighten monitoring, you build a machine that ships disconnected products into a market with bounded human attention. Management survives AI by changing its job: managers become connectors, editors, and protectors of the space people need to think, disagree, and keep searching when they throw away 95% of their AI-assisted work.

Four claims follow:

- **Perfect top-down control turns human teams into algorithmic warehouses:** optimizing for total visibility strips away autonomy and leaves no reason to keep humans instead of agents.
- **Disconnected teams build technically competent AI slop:** software fails users when it reflects machine metrics instead of human demand and expectations.
- **Bounded human attention makes editing scarcer than production:** humans can only consume so much in a day, so filtering out noise beats generating more output.
- **Managers survive by connecting people, editing noise, and keeping morale alive:** when teams discard 95% of what AI helps them produce, someone must protect experimental space and keep people searching for the 5% that matters.

## Perfect top-down control turns human teams into algorithmic warehouses.

Standard AI management theory starts from sound economics. In 1937, Ronald Coase argued in [*The Nature of the Firm*](https://rochelleterman.com/ir/sites/default/files/Coase%201937.pdf) that firms exist to avoid **transaction costs**: the time and money spent finding prices and writing contracts in open markets. In 2009, [Nicholas Bloom, Luis Garicano, Raffaella Sadun, and John Van Reenen](https://www.nber.org/papers/w14975) studied firms across the U.S. and seven European countries and split **information costs** (how cheaply a worker solves problems alone) from **communication costs** (how cheaply a boss monitors work and sends orders down the chain). Cheaper information gave frontline workers more autonomy; cheaper communication pulled control back to headquarters.

AI agents drop communication and monitoring costs near zero, which tempts executives to flatten every layer and run wide spans of control from the top. Push that logic to its end and you arrive at a familiar dystopia: the modern Amazon fulfillment center.

In a two-year ethnographic study of Amazon warehouses, [EunJeong Cheon and Ingrid Erickson](https://arxiv.org/html/2508.09438v1) documented **algorithmic management** in daily practice. Handheld scanners track every pick, set real-time pace, and log gaps as "time off task," feeding automated scores that managers use for discipline or firing. Workers have no freedom to improvise, slow down to fix an upstream mess, or learn from mistakes. Instead, they spend mental energy on defensive "work games" just to survive the metrics.

That is what perfect transparency and top-down span of control look like when applied to human beings. If you carry the same model into software and product work, one question follows: if one leader can monitor every step and specify every rule with zero friction, why keep humans on payroll at all? Run agents instead.

Companies keep human teams for what automated control loops destroy: curiosity, improvisation, judgment under ambiguity, and open disagreement. People only exercise those habits when management layers create protected pockets of autonomy where teams can try rough ideas, make mistakes without immediate punishment, and talk across silos. Management layers exist to protect creative space, alongside coordinating work.

## Disconnected teams build technically competent AI slop.

Stripping away those human spaces has a product cost that shows up quickly in the market. When teams stop talking to each other and stop spending real time with customers, their output starts matching the logic of the tools that built it.

People usually treat AI slop as lazy, broken, or hallucinated text. The deeper problem is harder to catch: AI slop is often a fast, polished, technically working product that sits completely disconnected from human demand and expectations. It mimics the habits of the machine rather than the taste, timing, and judgment of a real user.

Seventeen months after mandating "reflexive AI usage" at Shopify and tying hiring requests to AI proof, CEO Tobi Lütke told Shane Parrish on [*The Knowledge Project* podcast](https://www.searchenginejournal.com/shopify-ceo-ai-slop-grenades-coworkers/590292/) in September 2026: "The failure case now of lazy work is not lack of output." Employees were tossing unreviewed AI pull requests and bloated memos he called "slop grenades" onto coworkers' desks, replacing real conversation with machine-generated noise.

On the customer side, Klarna learned the same lesson a year earlier. After publicizing that its AI chatbot handled two-thirds of chats and the workload of 700 agents, CEO Sebastian Siemiatkowski told Bloomberg in May 2025 ([CX Dive](https://www.customerexperiencedive.com/news/klarna-reinvests-human-talent-customer-service-AI-chatbot/747586/)) that focusing too heavily on cost lowered quality, and Klarna resumed hiring human support staff. The bot answered quickly and cheaply, yet speed alone missed what anxious customers expected when something went wrong with their money.

Both failures stem from the same break. When organizations treat human connection as friction to automate away, employees stop thinking for their peers and products stop fitting the humans meant to use them.

## Bounded human attention makes editing scarcer than production.

That disconnect will hurt companies far more in the next five years because supply is exploding while human capacity stays fixed.

In 1971, Herbert Simon warned about this exact inversion in [*Designing Organizations for an Information-Rich World*](https://veryinteractive.net/pdfs/simon_designing-organizations-for-an-information-rich-world.pdf). "What information consumes is rather obvious: it consumes the attention of its recipients," Simon wrote. "Hence a wealth of information creates a poverty of attention." He added a practical design rule for any organizational unit: it only reduces the load on the rest of the company if it absorbs more information than it produces, meaning it "listens and thinks more than it speaks."

AI pushes Simon's **poverty of attention** to an extreme. Code, slide decks, marketing campaigns, and full software prototypes now cost a fraction of what they cost five years ago. Yet a human being still has twenty-four hours in a day, a fixed budget, and limited patience for new tools, messages, and features. There is a ceiling on how much any person can read, buy, or absorb.

When every competitor can ship ten times as many features and ten times as much content, raw volume loses its edge. The scarce work shifts from generating options to rejecting almost all of them. A sharp product team using AI might spin up twenty prototypes in a week and throw away nineteen, shipping only the 5% that solves a real human problem cleanly. In a world of cheap supply and bounded human consumption, editorial taste decides who wins customers.

## Managers survive by connecting people, editing noise, and keeping morale alive.

Returning to Ben Thompson's solo sprint and Ross Douthat's question about human leadership, the career picture for people in AI splits cleanly.

An ambitious engineer who hates internal politics now has a real path outside traditional hierarchies: build a small, sharp unit backed by agents and stay close to the code. Management stops being the only way to control large output.

Inside any company that still hires humans, however, the manager's job turns upside down. Status tracking, ticket chasing, and surveillance belong to software. The human manager who earns their seat does three concrete things:

- **Connect people to each other and to users:** keep engineers, designers, and operators talking directly so products match what real users expect rather than internal metrics.
- **Edit out the noise:** act as Simon's attention filter, rejecting slop grenades, killing bloated roadmaps, and enforcing clear taste so teams ship the 5% worth a customer's time.
- **Protect space and keep people searching:** when AI lets a team generate twenty drafts a week and you throw away 95% of them, people burn out or stop caring fast. Good managers give teams time and safety to test rough ideas, take responsibility for dead ends, and keep people motivated to hunt for the next idea that works.

Management began when one person's hands fell short of one person's ambition. Machines now supply endless hands, while human attention stays small. Organizations that keep humans on payroll will need managers who stop running surveillance loops and start protecting the time, safety, and direct contact people need to build things other humans actually want.

## Sources

- [The Individual Exception, Ben Thompson, Stratechery (Nov 24, 2026)](https://stratechery.com/2026/the-individual-exception/)
- [Stratechery/duo-desktop, GitHub repository](https://github.com/Stratechery/duo-desktop)
- [The Test for AI Superintelligence, Ross Douthat, The Free Press (Nov 24, 2026)](https://www.thefp.com/p/ross-douthat-test-ai-superintelligence)
- [The Nature of the Firm, Ronald H. Coase, Economica (1937)](https://rochelleterman.com/ir/sites/default/files/Coase%201937.pdf)
- [The distinct effects of Information Technology and Communication Technology on firm organization, Nicholas Bloom, Luis Garicano, Raffaella Sadun, and John Van Reenen, NBER Working Paper 14975 (2009; Management Science, 2014)](https://www.nber.org/papers/w14975)
- [Fulfillment of the Work Games: Warehouse Workers' Experiences with Algorithmic Management, EunJeong Cheon and Ingrid Erickson, PACMHCI / CSCW (Aug 2025)](https://arxiv.org/html/2508.09438v1)
- [Shopify CEO Warns AI 'Slop Grenades' Shift Work To Coworkers, Matt G. Southern, Search Engine Journal covering The Knowledge Project podcast (Sept 21, 2026)](https://www.searchenginejournal.com/shopify-ceo-ai-slop-grenades-coworkers/590292/)
- [Klarna changes its AI tune and again recruits humans for customer service, Kristen Doerer, CX Dive (May 9, 2025)](https://www.customerexperiencedive.com/news/klarna-reinvests-human-talent-customer-service-AI-chatbot/747586/)
- [Designing Organizations for an Information-Rich World, Herbert A. Simon (1971)](https://veryinteractive.net/pdfs/simon_designing-organizations-for-an-information-rich-world.pdf)
