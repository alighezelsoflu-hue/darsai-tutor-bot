# Math topics by grade: draft for the owner to correct

This is the draft of Mini App step 5's curriculum map (`modules/math/curriculum.py`): every grade's book, its
chapters in the book's order, and each chapter's topics. It was written from memory and checked against a few
online tables of contents (chapter names, and some lessons of ریاضی ۱، حسابان ۱، ریاضی ۲ and حسابان ۲), so the
topic lists in particular need the owner's corrections. Nothing goes live before they are corrected.

How to correct it: rename, cross out, add or move anything, in any form. The English names and the ids
(`like_this`) are mine; ids only become fixed when the map goes live.

Marks:
- ✍️ has practice questions now (one of the five existing practice topics, with its id unchanged)
- ↔ the same topic in another book: one mastery, one tutor conversation, one «خبرم کن»
- (?) unsure: please check against the book

Every other topic is "tutor only" until its practice questions are written (grade 12 first, then 10th and 11th).

## Grades and streams

| id | فارسی | English | Saved level (for old code) |
|---|---|---|---|
| `g7` | هفتم | Grade 7 | `middle_school` |
| `g8` | هشتم | Grade 8 | `middle_school` |
| `g9` | نهم | Grade 9 | `middle_school` |
| `g10` | دهم | Grade 10 | `high_school` |
| `g11` | یازدهم | Grade 11 | `high_school` |
| `g12` | دوازدهم | Grade 12 | `pre_college` |
| `uni` | دانشگاه | University | `university` |

Streams, for 11th and 12th only: `math` «ریاضی و فیزیک» (short, on buttons: «یازدهم ریاضی») / "Math-Physics";
`exp` «تجربی» («یازدهم تجربی») / "Experimental sciences".

The nine choices the student sees: هفتم · هشتم · نهم · دهم · یازدهم ریاضی · یازدهم تجربی · دوازدهم ریاضی ·
دوازدهم تجربی · دانشگاه.

## Books (one per grade and stream in step 5)

| id | Grade | Stream | فارسی | English |
|---|---|---|---|---|
| `math7` | 7th | | ریاضی هفتم | Math 7 |
| `math8` | 8th | | ریاضی هشتم | Math 8 |
| `math9` | 9th | | ریاضی نهم | Math 9 |
| `riazi1` | 10th | both | ریاضی ۱ | Math 1 |
| `hesaban1` | 11th | ریاضی و فیزیک | حسابان ۱ | Hesaban 1 (precalculus) |
| `riazi2` | 11th | تجربی | ریاضی ۲ | Math 2 |
| `hesaban2` | 12th | ریاضی و فیزیک | حسابان ۲ | Hesaban 2 (calculus) |
| `riazi3` | 12th | تجربی | ریاضی ۳ | Math 3 |
| `omumi1` | University | | ریاضی عمومی ۱ | Calculus 1 |
| `omumi2` | University | | ریاضی عمومی ۲ | Calculus 2 |
| `ode` | University | | معادلات دیفرانسیل | Differential equations |
| `engmath` | University | | ریاضیات مهندسی | Engineering mathematics |

University has four books, in study order (the owner's decision, 2 December 2026): the student picks one with the
book switch in the Math room, as 11th and 12th pick a stream.

Left out for now (open decision 2 in the plan): هندسه ۱، ۲ و ۳، آمار و احتمال (11th) and ریاضیات گسسته (12th) of
the math stream; ریاضی و آمار of the humanities stream.

The five practice topics today and their new places:

| id | Name today | Placed in |
|---|---|---|
| `linear_equations` | معادله‌ی درجه اول / Linear equations | هفتم فصل ۳، هشتم فصل ۴ |
| `algebra` | معادله‌ی پرانتزدار / Equations with brackets | هشتم فصل ۴ |
| `quadratics` | معادله‌ی درجه دوم / Quadratic equations | ریاضی ۱ فصل ۴، حسابان ۱ فصل ۱، ریاضی ۲ فصل ۱ |
| `precalculus` | تابع / Functions (proposed: مقدار تابع / Function values) | ریاضی ۱ فصل ۵ |
| `calculus` | مشتق / Derivatives (proposed: قاعده‌های مشتق‌گیری / Rules of differentiation) | حسابان ۲ فصل ۴، ریاضی ۳ فصل ۴، ریاضی عمومی ۱ فصل ۲ |

In this draft 9th grade has no practice topic yet, so its students keep today's level lists (معادله‌ی درجه اول).

---

## هفتم · ریاضی هفتم (`math7`)

**فصل ۱ · راهبردهای حل مسئله** · Problem-solving strategies · `math7_1`
1. الگوسازی · Finding a pattern · `ps_pattern`
2. رسم شکل · Drawing a picture · `ps_drawing`
3. حذف حالت‌های نامطلوب · Ruling out cases · `ps_elimination`
4. زیرمسئله · Breaking a problem into smaller ones · `ps_subproblems`
5. حل مسئله‌ی ساده‌تر · Solving a simpler problem · `ps_simpler`

(?) The book may also have «حدس و آزمایش» and «روش‌های نمادین».

**فصل ۲ · عددهای صحیح** · Integers · `math7_2`
1. یادآوری عددهای علامت‌دار · Signed numbers (review) · `signed_numbers`
2. جمع و تفریق عددهای صحیح · Adding and subtracting integers · `integer_add_sub`
3. ضرب و تقسیم عددهای صحیح · Multiplying and dividing integers · `integer_mul_div`

**فصل ۳ · جبر و معادله** · Algebra and equations · `math7_3`
1. الگوهای عددی · Number patterns · `number_patterns`
2. عبارت‌های جبری · Algebraic expressions · `algebraic_expressions`
3. مقدار عددی یک عبارت جبری · Evaluating an expression · `expression_value`
4. معادله‌ی درجه اول · Linear equations · `linear_equations` ✍️ ↔ هشتم فصل ۴

**فصل ۴ · هندسه و استدلال** · Geometry and reasoning · `math7_4`
1. روابط بین پاره‌خط‌ها · Relations between segments · `segment_relations`
2. روابط بین زاویه‌ها · Relations between angles · `angle_relations`
3. تبدیل‌های هندسی (تقارن، انتقال، دوران) · Geometric transformations · `transformations`
4. شکل‌های مساوی · Equal shapes · `equal_shapes`

**فصل ۵ · شمارنده‌ها و عددهای اول** · Divisors and primes · `math7_5`
1. شمارنده‌ها · Divisors · `divisors`
2. عددهای اول · Prime numbers · `primes`
3. بزرگ‌ترین شمارنده‌ی مشترک · Greatest common divisor · `gcd`
4. کوچک‌ترین مضرب مشترک · Least common multiple · `lcm`

**فصل ۶ · سطح و حجم** · Area and volume · `math7_6`
1. حجم‌های هندسی · Solid shapes · `solid_shapes`
2. محاسبه‌ی حجم‌های منشوری · Volume of prisms · `prism_volume`
3. مساحت جانبی و مساحت کل · Lateral and total surface area · `surface_area`
4. حجم و سطح · Volume and surface · `volume_vs_surface`

**فصل ۷ · توان و جذر** · Powers and square roots · `math7_7`
1. معرفی توان · Powers · `powers_intro`
2. محاسبه‌ی عبارت‌های توان‌دار · Expressions with powers · `power_expressions`
3. جذر و ریشه · Square roots · `square_roots`

**فصل ۸ · بردار و مختصات** · Vectors and coordinates · `math7_8`
1. پاره‌خط جهت‌دار · Directed segments · `directed_segments`
2. بردارهای مساوی و قرینه · Equal and opposite vectors · `equal_vectors`
3. مختصات · Coordinates · `coordinates`

**فصل ۹ · آمار و احتمال** · Statistics and probability · `math7_9`
1. جمع‌آوری و نمایش داده‌ها · Collecting and showing data · `data_display`
2. احتمال یا اندازه‌گیری شانس · Probability: measuring chance · `chance_7`

## هشتم · ریاضی هشتم (`math8`)

**فصل ۱ · عددهای صحیح و گویا** · Integers and rational numbers · `math8_1`
1. یادآوری عددهای صحیح · Integers (review) · `integers_review`
2. معرفی عددهای گویا · Rational numbers · `rational_numbers`
3. جمع و تفریق عددهای گویا · Adding and subtracting rational numbers · `rational_add_sub`
4. ضرب و تقسیم عددهای گویا · Multiplying and dividing rational numbers · `rational_mul_div`

**فصل ۲ · عددهای اول** · Prime numbers · `math8_2`
1. یادآوری عددهای اول · Prime numbers (review) · `primes_review`
2. تعیین عددهای اول · Finding primes (the sieve) · `prime_sieve`

**فصل ۳ · چندضلعی‌ها** · Polygons · `math8_3`
1. چندضلعی‌ها و تقارن · Polygons and symmetry · `polygon_symmetry`
2. توازی و تعامد · Parallel and perpendicular lines · `parallel_perpendicular`
3. چهارضلعی‌ها · Quadrilaterals · `quadrilaterals`
4. زاویه‌های داخلی · Interior angles · `interior_angles`
5. زاویه‌های خارجی · Exterior angles · `exterior_angles`

**فصل ۴ · جبر و معادله** · Algebra and equations · `math8_4`
1. ساده کردن عبارت‌های جبری · Simplifying expressions · `simplify_expressions`
2. پیدا کردن مقدار یک عبارت جبری · Evaluating expressions · `expression_value_8`
3. تجزیه‌ی عبارت‌های جبری · Factoring expressions · `factoring_8`
4. معادله‌ی درجه اول · Linear equations · `linear_equations` ✍️ ↔ هفتم فصل ۳
5. معادله‌ی پرانتزدار · Equations with brackets · `algebra` ✍️

**فصل ۵ · بردار و مختصات** · Vectors and coordinates · `math8_5`
1. جمع بردارها · Adding vectors · `vector_addition`
2. ضرب عدد در بردار · Multiplying a vector by a number · `vector_scaling`
3. بردارهای واحد مختصات · Unit vectors · `unit_vectors`

**فصل ۶ · مثلث** · Triangles · `math8_6`
1. رابطه‌ی فیثاغورس · The Pythagorean theorem · `pythagoras`
2. شکل‌های هم‌نهشت · Congruent shapes · `congruent_shapes`
3. مثلث‌های هم‌نهشت · Congruent triangles · `congruent_triangles`
4. هم‌نهشتی مثلث‌های قائم‌الزاویه · Congruent right triangles · `congruent_right`

**فصل ۷ · توان و جذر** · Powers and roots · `math8_7`
1. قانون‌های توان · Rules of powers · `power_rules`
2. تقسیم عددهای توان‌دار · Dividing powers · `power_division`
3. جذر تقریبی · Estimating square roots · `sqrt_estimate`
4. نمایش عددهای زیر رادیکال · Simplifying square roots · `radical_simplify`

**فصل ۸ · آمار و احتمال** · Statistics and probability · `math8_8`
1. دسته‌بندی داده‌ها · Grouping data · `data_grouping`
2. میانگین داده‌ها · The mean · `mean`
3. احتمال یا اندازه‌گیری شانس · Probability: measuring chance · `chance_8`

**فصل ۹ · دایره** · Circles · `math8_9`
1. خط و دایره · Lines and circles · `circle_lines`
2. زاویه‌های مرکزی · Central angles · `central_angles`
3. زاویه‌های محاطی · Inscribed angles · `inscribed_angles`

## نهم · ریاضی نهم (`math9`)

**فصل ۱ · مجموعه‌ها** · Sets · `math9_1`
1. معرفی مجموعه · Sets · `sets_intro`
2. مجموعه‌های برابر و نمایش مجموعه‌ها · Equal sets and writing sets · `set_notation`
3. اجتماع، اشتراک و تفاضل مجموعه‌ها · Union, intersection and difference · `set_operations`
4. مجموعه‌ها و احتمال · Sets and probability · `sets_probability`

**فصل ۲ · عددهای حقیقی** · Real numbers · `math9_2`
1. عددهای گویا · Rational numbers · `rationals_9`
2. عددهای حقیقی · Real numbers · `real_numbers`
3. قدر مطلق و محاسبه‌ی تقریبی · Absolute value and estimation · `abs_estimation`

**فصل ۳ · استدلال و اثبات در هندسه** · Reasoning and proof in geometry · `math9_3`
1. استدلال · Reasoning · `reasoning`
2. آشنایی با اثبات در هندسه · Proofs in geometry · `geometry_proof`
3. هم‌نهشتی مثلث‌ها · Congruent triangles · `triangle_congruence_9`
4. حل مسئله در هندسه · Geometry problems · `geometry_problems`
5. شکل‌های متشابه · Similar shapes · `similar_shapes`

**فصل ۴ · توان و ریشه** · Powers and roots · `math9_4`
1. توان صحیح · Integer exponents · `integer_exponents`
2. نماد علمی · Scientific notation · `scientific_notation`
3. ریشه‌گیری · Roots · `roots_9`
4. جمع و تفریق رادیکال‌ها · Adding and subtracting radicals · `radical_add_sub`

**فصل ۵ · عبارت‌های جبری** · Algebraic expressions · `math9_5`
1. عبارت‌های جبری و مفهوم اتحاد · Expressions and identities · `identities`
2. چند اتحاد دیگر، تجزیه و کاربردها · More identities and factoring · `factoring_9`
3. نابرابری‌ها و نامعادله‌ها · Inequalities · `linear_inequalities`

**فصل ۶ · خط و معادله‌های خطی** · Lines and linear equations · `math9_6`
1. معادله‌ی خط · The equation of a line · `line_equation`
2. شیب خط و عرض از مبدأ · Slope and intercept · `slope_intercept`
3. دستگاه معادله‌های خطی · Systems of linear equations · `linear_systems`

**فصل ۷ · عبارت‌های گویا** · Rational expressions · `math9_7`
1. معرفی و ساده کردن عبارت‌های گویا · Simplifying rational expressions · `rational_expressions`
2. محاسبات عبارت‌های گویا · Operations on rational expressions · `rational_expr_ops`
3. تقسیم چندجمله‌ای‌ها · Dividing polynomials · `polynomial_division`

**فصل ۸ · حجم و مساحت** · Volume and area · `math9_8`
1. حجم و مساحت شکل‌های فضایی · Volume and area of solids · `solids_9`
2. حجم و مساحت کره · Volume and area of a sphere · `sphere`
3. حجم هرم و مخروط · Volume of pyramids and cones · `pyramid_cone`

## دهم · ریاضی ۱ (`riazi1`, both streams)

**فصل ۱ · مجموعه، الگو و دنباله** · Sets, patterns and sequences · `riazi1_1`
1. مجموعه‌های متناهی و نامتناهی · Finite and infinite sets · `finite_infinite_sets`
2. متمم یک مجموعه · The complement of a set · `set_complement`
3. الگو و دنباله · Patterns and sequences · `sequences`
4. دنباله‌های حسابی و هندسی · Arithmetic and geometric sequences · `arith_geo_sequences`

**فصل ۲ · مثلثات** · Trigonometry · `riazi1_2`
1. نسبت‌های مثلثاتی · Trigonometric ratios · `trig_ratios`
2. دایره‌ی مثلثاتی · The unit circle · `unit_circle`
3. روابط بین نسبت‌های مثلثاتی · Relations between the ratios · `trig_identities`

**فصل ۳ · توان‌های گویا و عبارت‌های جبری** · Rational exponents and algebraic expressions · `riazi1_3`
1. ریشه‌ی nام · nth roots · `nth_roots`
2. توان‌های گویا · Rational exponents · `rational_exponents`
3. عبارت‌های جبری (اتحادها و تجزیه) · Identities and factoring · `factoring_10`

**فصل ۴ · معادله‌ها و نامعادله‌ها** · Equations and inequalities · `riazi1_4`
1. معادله‌ی درجه دوم · Quadratic equations · `quadratics` ✍️ ↔ حسابان ۱ فصل ۱، ریاضی ۲ فصل ۱
2. سهمی · Parabolas · `parabola`
3. تعیین علامت و نامعادله · Sign charts and inequalities · `sign_inequalities`

(?) The book may have «تعیین علامت» and «نامعادله‌ها» as two lessons.

**فصل ۵ · تابع** · Functions · `riazi1_5`
1. مفهوم تابع و بازنمایی‌های آن · Functions and their representations · `function_concept`
2. مقدار تابع · Function values · `precalculus` ✍️ (name today: تابع)
3. دامنه و برد تابع‌ها · Domain and range · `domain_range`
4. انواع تابع · Kinds of functions · `function_kinds`

**فصل ۶ · شمارش، بدون شمردن** · Counting without counting · `riazi1_6`
1. شمارش · Counting principles · `counting`
2. جایگشت · Permutations · `permutations`
3. ترکیب · Combinations · `combinations`

**فصل ۷ · آمار و احتمال** · Statistics and probability · `riazi1_7`
1. احتمال یا اندازه‌گیری شانس · Probability · `probability_10`
2. مقدمه‌ای بر علم آمار، جامعه و نمونه · Statistics: population and sample · `population_sample`
3. متغیر و انواع آن · Variables and their kinds · `variables`

## یازدهم ریاضی و فیزیک · حسابان ۱ (`hesaban1`)

**فصل ۱ · جبر و معادله** · Algebra and equations · `hesaban1_1`
1. مجموع جمله‌های دنباله‌های حسابی و هندسی · Sums of arithmetic and geometric sequences · `sequence_sums`
2. معادله‌ی درجه دوم · Quadratic equations · `quadratics` ✍️ ↔ ریاضی ۱ فصل ۴، ریاضی ۲ فصل ۱
3. معادله‌های گویا و گنگ · Rational and radical equations · `rational_radical_eq` ↔ ریاضی ۲ فصل ۱
4. قدر مطلق و ویژگی‌های آن · Absolute value · `absolute_value`
5. آشنایی با هندسه‌ی تحلیلی · Analytic geometry · `analytic_geometry` ↔ ریاضی ۲ فصل ۱

(?) The book's lesson 2 is «معادلات درجه دوم» (with the sum and product of the roots). Sharing `quadratics` with
10th grade means one mastery for both; the 11th-grade extras could become a topic of their own.

**فصل ۲ · تابع** · Functions · `hesaban1_2`
1. آشنایی با برخی از انواع تابع‌ها · More kinds of functions · `function_kinds_11` ↔ ریاضی ۲ فصل ۳
2. وارون تابع و تابع یک‌به‌یک · Inverse and one-to-one functions · `inverse_functions` ↔ ریاضی ۲ فصل ۳
3. اعمال جبری روی تابع‌ها و ترکیب تابع‌ها · Operations on functions and composition · `function_operations` ↔ ریاضی ۲ فصل ۳ (?)

**فصل ۳ · تابع‌های نمایی و لگاریتمی** · Exponential and logarithmic functions · `hesaban1_3`
1. تابع نمایی و ویژگی‌های آن · Exponential functions · `exponential_functions` ↔ ریاضی ۲ فصل ۵
2. تابع لگاریتمی و ویژگی‌های آن · Logarithmic functions · `log_functions` ↔ ریاضی ۲ فصل ۵
3. ویژگی‌های لگاریتم و حل معادله‌های لگاریتمی · Log rules and log equations · `log_rules` ↔ ریاضی ۲ فصل ۵

**فصل ۴ · مثلثات** · Trigonometry · `hesaban1_4`
1. رادیان · Radians · `radians` ↔ ریاضی ۲ فصل ۴
2. نسبت‌های مثلثاتی برخی زاویه‌ها · Ratios of special angles · `special_angles` ↔ ریاضی ۲ فصل ۴
3. تابع‌های مثلثاتی · Trigonometric functions · `trig_functions` ↔ ریاضی ۲ فصل ۴
4. نسبت‌های مثلثاتی مجموع و تفاضل دو زاویه · Sum and difference formulas · `sum_difference`

**فصل ۵ · حد و پیوستگی** · Limits and continuity · `hesaban1_5`
1. مفهوم حد و فرایندهای حدی · Limits · `limit_concept` ↔ ریاضی ۲ فصل ۶
2. حدهای یک‌طرفه · One-sided limits · `one_sided_limits` ↔ ریاضی ۲ فصل ۶
3. قضیه‌های حد · Limit rules · `limit_rules` ↔ ریاضی ۲ فصل ۶
4. محاسبه‌ی حد تابع‌های کسری · Limits of rational functions · `rational_limits`
5. پیوستگی · Continuity · `continuity` ↔ ریاضی ۲ فصل ۶

## یازدهم تجربی · ریاضی ۲ (`riazi2`)

**فصل ۱ · هندسه‌ی تحلیلی و جبر** · Analytic geometry and algebra · `riazi2_1`
1. آشنایی با هندسه‌ی تحلیلی · Analytic geometry · `analytic_geometry` ↔ حسابان ۱ فصل ۱
2. معادله‌ی درجه دوم · Quadratic equations · `quadratics` ✍️ ↔ ریاضی ۱ فصل ۴، حسابان ۱ فصل ۱
3. تابع درجه دوم · Quadratic functions · `quadratic_function`
4. معادله‌های گویا و گنگ · Rational and radical equations · `rational_radical_eq` ↔ حسابان ۱ فصل ۱

**فصل ۲ · هندسه** · Geometry · `riazi2_2`
1. ترسیم‌های هندسی · Geometric constructions · `constructions`
2. استدلال و قضیه‌ی تالس · Reasoning and Thales' theorem · `thales`
3. تشابه مثلث‌ها · Similar triangles · `similar_triangles`

**فصل ۳ · تابع** · Functions · `riazi2_3`
1. آشنایی با برخی از انواع تابع‌ها · More kinds of functions · `function_kinds_11` ↔ حسابان ۱ فصل ۲
2. وارون تابع و تابع یک‌به‌یک · Inverse and one-to-one functions · `inverse_functions` ↔ حسابان ۱ فصل ۲
3. اعمال جبری روی تابع‌ها و ترکیب تابع‌ها · Operations on functions and composition · `function_operations` ↔ حسابان ۱ فصل ۲ (?)

**فصل ۴ · مثلثات** · Trigonometry · `riazi2_4`
1. رادیان · Radians · `radians` ↔ حسابان ۱ فصل ۴
2. نسبت‌های مثلثاتی برخی زاویه‌ها · Ratios of special angles · `special_angles` ↔ حسابان ۱ فصل ۴
3. تابع‌های مثلثاتی · Trigonometric functions · `trig_functions` ↔ حسابان ۱ فصل ۴

**فصل ۵ · تابع‌های نمایی و لگاریتمی** · Exponential and logarithmic functions · `riazi2_5`
1. تابع نمایی و ویژگی‌های آن · Exponential functions · `exponential_functions` ↔ حسابان ۱ فصل ۳
2. تابع لگاریتمی و ویژگی‌های آن · Logarithmic functions · `log_functions` ↔ حسابان ۱ فصل ۳
3. ویژگی‌های لگاریتم و حل معادله‌های لگاریتمی · Log rules and log equations · `log_rules` ↔ حسابان ۱ فصل ۳

**فصل ۶ · حد و پیوستگی** · Limits and continuity · `riazi2_6`
1. مفهوم حد و فرایندهای حدی · Limits · `limit_concept` ↔ حسابان ۱ فصل ۵
2. حدهای یک‌طرفه · One-sided limits · `one_sided_limits` ↔ حسابان ۱ فصل ۵
3. قضیه‌های حد · Limit rules · `limit_rules` ↔ حسابان ۱ فصل ۵
4. پیوستگی · Continuity · `continuity` ↔ حسابان ۱ فصل ۵

**فصل ۷ · آمار و احتمال** · Statistics and probability · `riazi2_7`
1. احتمال شرطی و پیشامدهای مستقل · Conditional probability and independent events · `conditional_probability` ↔ ریاضی ۳ فصل ۷ (?)
2. آمار توصیفی: شاخص‌های مرکزی و پراکندگی · Measures of centre and spread · `descriptive_stats`

## دوازدهم ریاضی و فیزیک · حسابان ۲ (`hesaban2`)

**فصل ۱ · تابع** · Functions · `hesaban2_1`
1. تبدیل نمودار تابع‌ها · Transforming graphs · `graph_transformations`
2. تابع درجه سوم و تابع‌های یکنوا · Cubic and monotonic functions · `cubic_monotonic`
3. بخش‌پذیری و تقسیم · Divisibility and division of polynomials · `polynomial_divisibility`

**فصل ۲ · مثلثات** · Trigonometry · `hesaban2_2`
1. تناوب و تانژانت · Periodicity and tangent · `period_tangent` ↔ ریاضی ۳ فصل ۲
2. معادله‌های مثلثاتی · Trigonometric equations · `trig_equations` ↔ ریاضی ۳ فصل ۲

**فصل ۳ · حدهای نامتناهی و حد در بی‌نهایت** · Infinite limits and limits at infinity · `hesaban2_3`
1. حدهای نامتناهی · Infinite limits · `infinite_limits` ↔ ریاضی ۳ فصل ۳
2. حد در بی‌نهایت · Limits at infinity · `limits_at_infinity` ↔ ریاضی ۳ فصل ۳

**فصل ۴ · مشتق** · Derivatives · `hesaban2_4`
1. آشنایی با مفهوم مشتق · The idea of the derivative · `derivative_concept` ↔ ریاضی ۳ فصل ۴
2. قاعده‌های مشتق‌گیری · Rules of differentiation · `calculus` ✍️ ↔ ریاضی ۳ فصل ۴، ریاضی عمومی ۱ فصل ۲ (name today: مشتق)
3. مشتق‌پذیری و پیوستگی · Differentiability and continuity · `differentiability` ↔ ریاضی ۳ فصل ۴
4. آهنگ متوسط تغییر و آهنگ لحظه‌ای تغییر · Average and instantaneous rate of change · `rate_of_change` ↔ ریاضی ۳ فصل ۴

(?) The book's lessons are «آشنایی با مفهوم مشتق»، «مشتق‌پذیری و پیوستگی» and «آهنگ متوسط تغییر و آهنگ لحظه‌ای
تغییر»; the rules of differentiation sit inside them. They are a topic of their own here because the practice
questions (the power rule) are about them.

**فصل ۵ · کاربردهای مشتق** · Applications of derivatives · `hesaban2_5`
1. اکسترمم‌های تابع و تابع‌های صعودی و نزولی · Extrema; increasing and decreasing functions · `extrema` ↔ ریاضی ۳ فصل ۵
2. جهت تقعر نمودار و نقطه‌ی عطف · Concavity and inflection points · `concavity`
3. رسم نمودار تابع · Sketching graphs · `curve_sketching`

## دوازدهم تجربی · ریاضی ۳ (`riazi3`)

**فصل ۱ · تابع** · Functions · `riazi3_1` (?) lessons unsure
1. تابع‌های چندجمله‌ای · Polynomial functions · `polynomial_functions`
2. تابع‌های صعودی و نزولی · Increasing and decreasing functions · `monotonic_functions`
3. ترکیب تابع‌ها · Composition of functions · `function_composition`

**فصل ۲ · مثلثات** · Trigonometry · `riazi3_2`
1. تناوب و تانژانت · Periodicity and tangent · `period_tangent` ↔ حسابان ۲ فصل ۲
2. معادله‌های مثلثاتی · Trigonometric equations · `trig_equations` ↔ حسابان ۲ فصل ۲

**فصل ۳ · حدهای نامتناهی و حد در بی‌نهایت** · Infinite limits and limits at infinity · `riazi3_3`
1. حدهای نامتناهی · Infinite limits · `infinite_limits` ↔ حسابان ۲ فصل ۳
2. حد در بی‌نهایت · Limits at infinity · `limits_at_infinity` ↔ حسابان ۲ فصل ۳

**فصل ۴ · مشتق** · Derivatives · `riazi3_4`
1. آشنایی با مفهوم مشتق · The idea of the derivative · `derivative_concept` ↔ حسابان ۲ فصل ۴
2. قاعده‌های مشتق‌گیری · Rules of differentiation · `calculus` ✍️ ↔ حسابان ۲ فصل ۴، ریاضی عمومی ۱ فصل ۲
3. مشتق‌پذیری و پیوستگی · Differentiability and continuity · `differentiability` ↔ حسابان ۲ فصل ۴
4. آهنگ متوسط تغییر و آهنگ لحظه‌ای تغییر · Average and instantaneous rate of change · `rate_of_change` ↔ حسابان ۲ فصل ۴

**فصل ۵ · کاربرد مشتق** · Applications of derivatives · `riazi3_5`
1. اکسترمم‌های تابع و تابع‌های صعودی و نزولی · Extrema; increasing and decreasing functions · `extrema` ↔ حسابان ۲ فصل ۵
2. بهینه‌سازی · Optimisation · `optimization` (?)

**فصل ۶ · هندسه** · Geometry · `riazi3_6`
1. تفکر تجسمی · Visual thinking (solids and cross-sections) · `visual_thinking`
2. آشنایی با مقطع‌های مخروطی (دایره، بیضی، سهمی) · Conic sections · `conic_sections`

**فصل ۷ · احتمال** · Probability · `riazi3_7`
1. احتمال شرطی و پیشامدهای مستقل · Conditional probability and independent events · `conditional_probability` ↔ ریاضی ۲ فصل ۷ (?)
2. قانون احتمال کل · The law of total probability · `total_probability`

## دانشگاه · ریاضی عمومی ۱ (`omumi1`)

The chapters follow the usual first-semester course; universities differ. (?) Many start with اعداد مختلط and a
review of functions (a chapter 0 if wanted; اعداد مختلط would then be shared with ریاضیات مهندسی فصل ۴), and many
add مختصات قطبی و منحنی‌های پارامتری.

**فصل ۱ · حد و پیوستگی** · Limits and continuity · `omumi1_1`
1. حد و قضیه‌های آن · Limits and limit laws · `uni_limits`
2. پیوستگی · Continuity · `uni_continuity`

**فصل ۲ · مشتق** · Derivatives · `omumi1_2`
1. تعریف مشتق · The definition of the derivative · `uni_derivative_def`
2. قاعده‌های مشتق‌گیری · Rules of differentiation · `calculus` ✍️ ↔ حسابان ۲ فصل ۴، ریاضی ۳ فصل ۴
3. قاعده‌ی زنجیره‌ای · The chain rule · `chain_rule`
4. مشتق تابع‌های مثلثاتی، نمایی و لگاریتمی · Derivatives of trig, exponential and log functions · `elementary_derivatives`
5. مشتق ضمنی · Implicit differentiation · `implicit_diff`

**فصل ۳ · کاربرد مشتق** · Applications of derivatives · `omumi1_3`
1. قضیه‌ی مقدار میانگین · The mean value theorem · `mean_value_theorem`
2. اکسترمم و رسم نمودار · Extrema and curve sketching · `uni_extrema`
3. قاعده‌ی هوپیتال · L'Hôpital's rule · `lhopital`
4. بهینه‌سازی · Optimisation · `uni_optimization`

**فصل ۴ · انتگرال** · Integrals · `omumi1_4`
1. تابع اولیه و انتگرال نامعین · Antiderivatives · `antiderivatives`
2. مجموع ریمان و انتگرال معین · Riemann sums and the definite integral · `definite_integral`
3. قضیه‌ی اساسی حساب دیفرانسیل و انتگرال · The fundamental theorem of calculus · `fundamental_theorem`

**فصل ۵ · روش‌های انتگرال‌گیری** · Integration techniques · `omumi1_5`
1. تغییر متغیر · Substitution · `substitution`
2. انتگرال‌گیری جزءبه‌جزء · Integration by parts · `by_parts`
3. انتگرال‌های مثلثاتی و جانشانی مثلثاتی · Trigonometric integrals and substitution · `trig_integrals`
4. کسرهای جزئی · Partial fractions · `partial_fractions`

**فصل ۶ · کاربرد انتگرال** · Applications of integrals · `omumi1_6`
1. مساحت بین دو منحنی · Area between curves · `area_between`
2. حجم جسم دوار · Volumes of revolution · `volume_revolution`
3. طول قوس · Arc length · `arc_length`

**فصل ۷ · دنباله و سری** · Sequences and series · `omumi1_7`
1. دنباله‌ها · Sequences · `uni_sequences`
2. سری‌ها و آزمون‌های همگرایی · Series and convergence tests · `series_tests`
3. سری توانی و سری تیلور · Power series and Taylor series · `power_series` ↔ معادلات دیفرانسیل فصل ۴

## دانشگاه · ریاضی عمومی ۲ (`omumi2`)

Started from the review session's draft and the usual syllabus. (?) Some universities teach the matrices chapter
here, others leave it to a linear algebra course; some teach it first.

**فصل ۱ · بردار و هندسه‌ی فضایی** · Vectors and the geometry of space · `omumi2_1`
1. بردار در فضا · Vectors in space · `space_vectors`
2. ضرب داخلی و ضرب خارجی · Dot and cross products · `dot_cross_product`
3. خط و صفحه در فضا · Lines and planes in space · `lines_planes`
4. رویه‌های درجه دوم · Quadric surfaces · `quadric_surfaces`
5. مختصات استوانه‌ای و کروی · Cylindrical and spherical coordinates · `cyl_sph_coords`

**فصل ۲ · ماتریس و دستگاه معادله‌های خطی** · Matrices and linear systems · `omumi2_2` (?)
1. ماتریس و دترمینان · Matrices and determinants · `matrices_determinants`
2. دستگاه معادله‌های خطی و روش حذفی گاوس · Linear systems and Gaussian elimination · `matrix_linear_systems`
3. مقدار ویژه و بردار ویژه · Eigenvalues and eigenvectors · `eigenvalues` ↔ معادلات دیفرانسیل فصل ۶

**فصل ۳ · تابع‌های برداری** · Vector functions · `omumi2_3`
1. منحنی‌های فضایی و تابع‌های برداری · Space curves and vector functions · `space_curves`
2. مشتق و انتگرال تابع برداری (سرعت و شتاب) · Derivatives and integrals of vector functions · `vector_function_calc`
3. طول قوس در فضا · Arc length in space · `space_arc_length`
4. انحنا و بردارهای یکه‌ی مماس، قائم و دوقائم · Curvature and the unit tangent, normal and binormal · `curvature_tnb`

**فصل ۴ · تابع‌های چندمتغیره** · Functions of several variables · `omumi2_4`
1. دامنه و نمودار · Domains and graphs · `multivar_functions`
2. حد و پیوستگی · Limits and continuity · `multivar_limits`
3. مشتق جزئی · Partial derivatives · `partial_derivatives`
4. قاعده‌ی زنجیره‌ای · The chain rule · `multivar_chain_rule`
5. مشتق جهتی و گرادیان · Directional derivatives and the gradient · `gradient`
6. صفحه‌ی مماس و تقریب خطی · Tangent planes and linear approximation · `tangent_planes`
7. اکسترمم و ضریب‌های لاگرانژ · Extrema and Lagrange multipliers · `multivar_extrema`

**فصل ۵ · انتگرال‌های چندگانه** · Multiple integrals · `omumi2_5`
1. انتگرال دوگانه · Double integrals · `double_integrals`
2. تعویض ترتیب انتگرال‌گیری · Changing the order of integration · `order_of_integration`
3. انتگرال دوگانه در مختصات قطبی · Double integrals in polar coordinates · `polar_double_integrals`
4. انتگرال سه‌گانه · Triple integrals · `triple_integrals`
5. انتگرال سه‌گانه در مختصات استوانه‌ای و کروی · Triple integrals in cylindrical and spherical coordinates · `cyl_sph_integrals`
6. تغییر متغیر و ژاکوبی · Change of variables and the Jacobian · `jacobian`
7. کاربردها (مساحت، حجم، جرم و مرکز جرم) · Applications: area, volume, mass, centre of mass · `multiple_integral_apps`

**فصل ۶ · آنالیز برداری** · Vector calculus · `omumi2_6`
1. میدان برداری · Vector fields · `vector_fields`
2. انتگرال خط · Line integrals · `line_integrals`
3. میدان پایستار و تابع پتانسیل · Conservative fields and potential functions · `conservative_fields`
4. قضیه‌ی گرین · Green's theorem · `greens_theorem`
5. انتگرال سطح · Surface integrals · `surface_integrals`
6. قضیه‌ی دیورژانس · The divergence theorem · `divergence_theorem`
7. قضیه‌ی استوکس · Stokes' theorem · `stokes_theorem`

## دانشگاه · معادلات دیفرانسیل (`ode`)

**فصل ۱ · مفهوم‌های مقدماتی** · Basic ideas · `ode_1`
1. دسته‌بندی معادله‌های دیفرانسیل: مرتبه و خطی بودن · Classifying equations: order and linearity · `ode_classification`
2. جواب عمومی و جواب خصوصی · General and particular solutions · `ode_solutions`
3. مسئله‌ی مقدار اولیه · Initial value problems · `initial_value_problems`

**فصل ۲ · معادله‌های مرتبه‌ی اول** · First-order equations · `ode_2`
1. معادله‌های جدایی‌پذیر · Separable equations · `separable_eq`
2. معادله‌های همگن · Homogeneous equations · `homogeneous_first_order`
3. معادله‌ی خطی مرتبه‌ی اول · Linear first-order equations · `linear_first_order`
4. معادله‌های کامل و عامل انتگرال‌ساز · Exact equations and integrating factors · `exact_eq`
5. معادله‌ی برنولی · Bernoulli equations · `bernoulli_eq`
6. معادله‌ی ریکاتی · Riccati equations · `riccati_eq`
7. کاربردها (رشد و زوال، سرمایش، مسیرهای قائم) · Applications: growth and decay, cooling, orthogonal trajectories · `first_order_apps`

(?) Persian name: «جدایی‌پذیر» or «تفکیک‌پذیر» (the review session wrote «جداپذیر»).

**فصل ۳ · معادله‌های خطی مرتبه‌ی دوم و بالاتر** · Linear equations of second and higher order · `ode_3`
1. وابستگی خطی و رونسکین · Linear independence and the Wronskian · `wronskian` (?)
2. کاهش مرتبه · Reduction of order · `reduction_of_order`
3. ضریب‌های ثابت و معادله‌ی مشخصه · Constant coefficients and the characteristic equation · `characteristic_eq`
4. روش ضریب‌های نامعین · Undetermined coefficients · `undetermined_coeffs`
5. روش تغییر پارامتر · Variation of parameters · `variation_of_params`
6. معادله‌ی اویلر–کوشی · Cauchy–Euler equations · `cauchy_euler`
7. کاربردها (ارتعاش، مدار RLC) · Applications: vibrations and RLC circuits · `second_order_apps`

**فصل ۴ · جواب سری** · Series solutions · `ode_4`
1. سری توانی و سری تیلور · Power series and Taylor series · `power_series` ↔ ریاضی عمومی ۱ فصل ۷ (the review at the start of the chapter)
2. جواب سری حول نقطه‌ی عادی · Series solutions about ordinary points · `ordinary_points`
3. نقطه‌ی تکین منظم و روش فروبنیوس · Regular singular points and the Frobenius method · `frobenius`
4. معادله‌های بسل و لژاندر · Bessel and Legendre equations · `bessel_legendre`

**فصل ۵ · تبدیل لاپلاس** · The Laplace transform · `ode_5`
1. تعریف و ویژگی‌های تبدیل لاپلاس · Definition and properties · `laplace_basics`
2. تبدیل لاپلاس معکوس · The inverse transform · `inverse_laplace`
3. حل مسئله‌ی مقدار اولیه با تبدیل لاپلاس · Solving initial value problems · `laplace_ivp`
4. تابع پله‌ای و تابع ضربه · Step and impulse functions · `step_impulse`
5. کانولوشن · Convolution · `convolution`

(?) Some courses teach the Laplace transform before series solutions.

**فصل ۶ · دستگاه معادله‌های دیفرانسیل خطی** · Systems of linear differential equations · `ode_6`
1. روش حذفی · The elimination method · `elimination_systems`
2. مقدار ویژه و بردار ویژه · Eigenvalues and eigenvectors · `eigenvalues` ↔ ریاضی عمومی ۲ فصل ۲
3. روش ماتریسی · The matrix method · `matrix_method_systems`

## دانشگاه · ریاضیات مهندسی (`engmath`)

(?) Some universities teach the complex-function chapters (۴ to ۸) first.

**فصل ۱ · سری فوریه** · Fourier series · `engmath_1`
1. تابع‌های متناوب · Periodic functions · `periodic_functions`
2. سری فوریه · Fourier series · `fourier_series`
3. سری‌های سینوسی و کسینوسی (بسط نیم‌دامنه) · Sine and cosine series (half-range expansions) · `half_range`

**فصل ۲ · انتگرال و تبدیل فوریه** · The Fourier integral and transform · `engmath_2`
1. انتگرال فوریه · The Fourier integral · `fourier_integral`
2. تبدیل فوریه و ویژگی‌های آن · The Fourier transform and its properties · `fourier_transform`

**فصل ۳ · معادله‌های با مشتق‌های جزئی** · Partial differential equations · `engmath_3`
1. مفهوم‌های مقدماتی و دسته‌بندی · Basic ideas and classification · `pde_basics` (?)
2. روش جداسازی متغیرها · Separation of variables · `separation_of_variables`
3. معادله‌ی موج · The wave equation · `wave_equation`
4. معادله‌ی گرما · The heat equation · `heat_equation`
5. معادله‌ی لاپلاس · Laplace's equation · `laplace_equation`

(?) The review session listed separation of variables last; here it comes before the three equations, which it is
used to solve.

**فصل ۴ · تابع‌های مختلط** · Complex functions · `engmath_4`
1. یادآوری عددهای مختلط · Complex numbers (review) · `complex_numbers`
2. تابع تحلیلی · Analytic functions · `analytic_functions`
3. معادله‌های کوشی–ریمان · The Cauchy–Riemann equations · `cauchy_riemann`
4. تابع‌های مقدماتی مختلط (نمایی، لگاریتمی، مثلثاتی) · Elementary complex functions · `elementary_complex`

**فصل ۵ · انتگرال مختلط** · Complex integration · `engmath_5`
1. انتگرال خط مختلط · Complex line integrals · `complex_line_integrals`
2. قضیه‌ی کوشی · Cauchy's theorem · `cauchy_theorem`
3. فرمول انتگرال کوشی · Cauchy's integral formula · `cauchy_integral_formula`

**فصل ۶ · سری‌های مختلط** · Complex series · `engmath_6`
1. سری توانی مختلط · Complex power series · `complex_power_series`
2. سری تیلور و سری لوران · Taylor and Laurent series · `laurent_series`
3. نقطه‌های تکین و صفرها · Singularities and zeros · `singularities`

**فصل ۷ · مانده‌ها** · Residues · `engmath_7`
1. قضیه‌ی مانده · The residue theorem · `residue_theorem`
2. محاسبه‌ی انتگرال‌های حقیقی با مانده · Real integrals by residues · `real_integrals_residues`

**فصل ۸ · نگاشت همدیس** · Conformal mapping · `engmath_8`
1. نگاشت‌های مقدماتی (خطی، وارون، کسری خطی) · Elementary mappings (linear, inversion, Möbius) · `elementary_mappings`
2. کاربردهای نگاشت همدیس · Applications of conformal mapping · `conformal_apps`

---

In all: 12 books, 84 chapters, 299 topic places, 268 distinct topics (5 with practice).
