"""The curriculum map (Mini App step 5): every grade's math books, their chapters in the book's order, and each
chapter's topics, with every name in Persian and English. No Telegram and no web objects.

- A **topic** has a stable id (lowercase English, at most 24 characters), used in routes, mastery and the tutor's
  memory: once live, an id never changes (a wrong name is fixed, the id stays).
- A topic can be in several chapters (e.g. `quadratics` in ریاضی ۱، حسابان ۱ and ریاضی ۲): one mastery row, one tutor
  conversation, one 🔔 Notify me, a search entry per place.
- A topic **has practice** when it has a generator in topics.TOPIC_MODULES (with its lesson()). Its mastery row is
  keyed by the generator's level (topics.TOPIC_LEVEL), whichever book it is opened from.
- Book and chapter ids appear only in the app's routes. A chapter's id is "<book>_<number>".
- All names live here, like course names in modules/courses.py (the one other exception to "all text in i18n").

The draft for the owner to correct is docs/math-curriculum-draft.md; BOOKS_DATA below was made from it, and the
two change together.

A student's **place** is what their lists follow: their grade choice ("g10", "g12-exp", see grades.py), or before
they gave it, their level (modules/math/shared.place_of).
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from modules.i18n import level_label, local_digits, t

from .demo import NAMES as DEMO_NAMES
from .grades import CHOICES, GRADE_LEVEL, GRADES, LEVEL_GRADE, STREAM_GRADES, STREAMS, split_choice
from .topics import TOPIC_LEVEL, TOPIC_MODULES, topics_for_level

TOPIC_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
# Memory topics with another meaning (modules/ai.py, the general math tutor).
RESERVED_IDS = ("general", "math")

# (فارسی, English)
GRADE_NAMES = {
    "g7": ("هفتم", "Grade 7"), "g8": ("هشتم", "Grade 8"), "g9": ("نهم", "Grade 9"), "g10": ("دهم", "Grade 10"),
    "g11": ("یازدهم", "Grade 11"), "g12": ("دوازدهم", "Grade 12"), "uni": ("دانشگاه", "University"),
}
STREAM_NAMES = {"math": ("ریاضی و فیزیک", "Math-Physics"), "exp": ("تجربی", "Experimental sciences")}
# The room's grade strip: short, so most of the seven fit on a phone.
GRADE_SHORT = {"g7": ("هفتم", "7th"), "g8": ("هشتم", "8th"), "g9": ("نهم", "9th"), "g10": ("دهم", "10th"),
               "g11": ("یازدهم", "11th"), "g12": ("دوازدهم", "12th"), "uni": ("دانشگاه", "University")}
# The grade choices as buttons and first lines show them.
CHOICE_NAMES = {
    "g7": ("هفتم", "Grade 7"), "g8": ("هشتم", "Grade 8"), "g9": ("نهم", "Grade 9"), "g10": ("دهم", "Grade 10"),
    "g11-math": ("یازدهم ریاضی", "Grade 11 · Math-Physics"), "g11-exp": ("یازدهم تجربی", "Grade 11 · Experimental"),
    "g12-math": ("دوازدهم ریاضی", "Grade 12 · Math-Physics"), "g12-exp": ("دوازدهم تجربی", "Grade 12 · Experimental"),
    "uni": ("دانشگاه", "University"),
}
# The book switch for university (the room): short names.
BOOK_SHORT = {"omumi1": ("عمومی ۱", "Calculus 1"), "omumi2": ("عمومی ۲", "Calculus 2"),
              "ode": ("معادلات دیفرانسیل", "Differential equations"), "engmath": ("ریاضیات مهندسی", "Engineering math")}

BOOKS_DATA = (
    ("math7", "g7", None, "ریاضی هفتم", "Math 7", (
        ("راهبردهای حل مسئله", "Problem-solving strategies", (
            ("ps_pattern", "الگوسازی", "Finding a pattern"),
            ("ps_drawing", "رسم شکل", "Drawing a picture"),
            ("ps_elimination", "حذف حالت‌های نامطلوب", "Ruling out cases"),
            ("ps_subproblems", "زیرمسئله", "Breaking a problem into smaller ones"),
            ("ps_simpler", "حل مسئله‌ی ساده‌تر", "Solving a simpler problem"),
        )),
        ("عددهای صحیح", "Integers", (
            ("signed_numbers", "یادآوری عددهای علامت‌دار", "Signed numbers (review)"),
            ("integer_add_sub", "جمع و تفریق عددهای صحیح", "Adding and subtracting integers"),
            ("integer_mul_div", "ضرب و تقسیم عددهای صحیح", "Multiplying and dividing integers"),
        )),
        ("جبر و معادله", "Algebra and equations", (
            ("number_patterns", "الگوهای عددی", "Number patterns"),
            ("algebraic_expressions", "عبارت‌های جبری", "Algebraic expressions"),
            ("expression_value", "مقدار عددی یک عبارت جبری", "Evaluating an expression"),
            ("linear_equations", "معادله‌ی درجه اول", "Linear equations"),
        )),
        ("هندسه و استدلال", "Geometry and reasoning", (
            ("segment_relations", "روابط بین پاره‌خط‌ها", "Relations between segments"),
            ("angle_relations", "روابط بین زاویه‌ها", "Relations between angles"),
            ("transformations", "تبدیل‌های هندسی (تقارن، انتقال، دوران)", "Geometric transformations"),
            ("equal_shapes", "شکل‌های مساوی", "Equal shapes"),
        )),
        ("شمارنده‌ها و عددهای اول", "Divisors and primes", (
            ("divisors", "شمارنده‌ها", "Divisors"),
            ("primes", "عددهای اول", "Prime numbers"),
            ("gcd", "بزرگ‌ترین شمارنده‌ی مشترک", "Greatest common divisor"),
            ("lcm", "کوچک‌ترین مضرب مشترک", "Least common multiple"),
        )),
        ("سطح و حجم", "Area and volume", (
            ("solid_shapes", "حجم‌های هندسی", "Solid shapes"),
            ("prism_volume", "محاسبه‌ی حجم‌های منشوری", "Volume of prisms"),
            ("surface_area", "مساحت جانبی و مساحت کل", "Lateral and total surface area"),
            ("volume_vs_surface", "حجم و سطح", "Volume and surface"),
        )),
        ("توان و جذر", "Powers and square roots", (
            ("powers_intro", "معرفی توان", "Powers"),
            ("power_expressions", "محاسبه‌ی عبارت‌های توان‌دار", "Expressions with powers"),
            ("square_roots", "جذر و ریشه", "Square roots"),
        )),
        ("بردار و مختصات", "Vectors and coordinates", (
            ("directed_segments", "پاره‌خط جهت‌دار", "Directed segments"),
            ("equal_vectors", "بردارهای مساوی و قرینه", "Equal and opposite vectors"),
            ("coordinates", "مختصات", "Coordinates"),
        )),
        ("آمار و احتمال", "Statistics and probability", (
            ("data_display", "جمع‌آوری و نمایش داده‌ها", "Collecting and showing data"),
            ("chance_7", "احتمال یا اندازه‌گیری شانس", "Probability: measuring chance"),
        )),
    )),
    ("math8", "g8", None, "ریاضی هشتم", "Math 8", (
        ("عددهای صحیح و گویا", "Integers and rational numbers", (
            ("integers_review", "یادآوری عددهای صحیح", "Integers (review)"),
            ("rational_numbers", "معرفی عددهای گویا", "Rational numbers"),
            ("rational_add_sub", "جمع و تفریق عددهای گویا", "Adding and subtracting rational numbers"),
            ("rational_mul_div", "ضرب و تقسیم عددهای گویا", "Multiplying and dividing rational numbers"),
        )),
        ("عددهای اول", "Prime numbers", (
            ("primes_review", "یادآوری عددهای اول", "Prime numbers (review)"),
            ("prime_sieve", "تعیین عددهای اول", "Finding primes (the sieve)"),
        )),
        ("چندضلعی‌ها", "Polygons", (
            ("polygon_symmetry", "چندضلعی‌ها و تقارن", "Polygons and symmetry"),
            ("parallel_perpendicular", "توازی و تعامد", "Parallel and perpendicular lines"),
            ("quadrilaterals", "چهارضلعی‌ها", "Quadrilaterals"),
            ("interior_angles", "زاویه‌های داخلی", "Interior angles"),
            ("exterior_angles", "زاویه‌های خارجی", "Exterior angles"),
        )),
        ("جبر و معادله", "Algebra and equations", (
            ("simplify_expressions", "ساده کردن عبارت‌های جبری", "Simplifying expressions"),
            ("expression_value_8", "پیدا کردن مقدار یک عبارت جبری", "Evaluating expressions"),
            ("factoring_8", "تجزیه‌ی عبارت‌های جبری", "Factoring expressions"),
            "linear_equations",
            ("algebra", "معادله‌ی پرانتزدار", "Equations with brackets"),
        )),
        ("بردار و مختصات", "Vectors and coordinates", (
            ("vector_addition", "جمع بردارها", "Adding vectors"),
            ("vector_scaling", "ضرب عدد در بردار", "Multiplying a vector by a number"),
            ("unit_vectors", "بردارهای واحد مختصات", "Unit vectors"),
        )),
        ("مثلث", "Triangles", (
            ("pythagoras", "رابطه‌ی فیثاغورس", "The Pythagorean theorem"),
            ("congruent_shapes", "شکل‌های هم‌نهشت", "Congruent shapes"),
            ("congruent_triangles", "مثلث‌های هم‌نهشت", "Congruent triangles"),
            ("congruent_right", "هم‌نهشتی مثلث‌های قائم‌الزاویه", "Congruent right triangles"),
        )),
        ("توان و جذر", "Powers and roots", (
            ("power_rules", "قانون‌های توان", "Rules of powers"),
            ("power_division", "تقسیم عددهای توان‌دار", "Dividing powers"),
            ("sqrt_estimate", "جذر تقریبی", "Estimating square roots"),
            ("radical_simplify", "نمایش عددهای زیر رادیکال", "Simplifying square roots"),
        )),
        ("آمار و احتمال", "Statistics and probability", (
            ("data_grouping", "دسته‌بندی داده‌ها", "Grouping data"),
            ("mean", "میانگین داده‌ها", "The mean"),
            ("chance_8", "احتمال یا اندازه‌گیری شانس", "Probability: measuring chance"),
        )),
        ("دایره", "Circles", (
            ("circle_lines", "خط و دایره", "Lines and circles"),
            ("central_angles", "زاویه‌های مرکزی", "Central angles"),
            ("inscribed_angles", "زاویه‌های محاطی", "Inscribed angles"),
        )),
    )),
    ("math9", "g9", None, "ریاضی نهم", "Math 9", (
        ("مجموعه‌ها", "Sets", (
            ("sets_intro", "معرفی مجموعه", "Sets"),
            ("set_notation", "مجموعه‌های برابر و نمایش مجموعه‌ها", "Equal sets and writing sets"),
            ("set_operations", "اجتماع، اشتراک و تفاضل مجموعه‌ها", "Union, intersection and difference"),
            ("sets_probability", "مجموعه‌ها و احتمال", "Sets and probability"),
        )),
        ("عددهای حقیقی", "Real numbers", (
            ("rationals_9", "عددهای گویا", "Rational numbers"),
            ("real_numbers", "عددهای حقیقی", "Real numbers"),
            ("abs_estimation", "قدر مطلق و محاسبه‌ی تقریبی", "Absolute value and estimation"),
        )),
        ("استدلال و اثبات در هندسه", "Reasoning and proof in geometry", (
            ("reasoning", "استدلال", "Reasoning"),
            ("geometry_proof", "آشنایی با اثبات در هندسه", "Proofs in geometry"),
            ("triangle_congruence_9", "هم‌نهشتی مثلث‌ها", "Congruent triangles"),
            ("geometry_problems", "حل مسئله در هندسه", "Geometry problems"),
            ("similar_shapes", "شکل‌های متشابه", "Similar shapes"),
        )),
        ("توان و ریشه", "Powers and roots", (
            ("integer_exponents", "توان صحیح", "Integer exponents"),
            ("scientific_notation", "نماد علمی", "Scientific notation"),
            ("roots_9", "ریشه‌گیری", "Roots"),
            ("radical_add_sub", "جمع و تفریق رادیکال‌ها", "Adding and subtracting radicals"),
        )),
        ("عبارت‌های جبری", "Algebraic expressions", (
            ("identities", "عبارت‌های جبری و مفهوم اتحاد", "Expressions and identities"),
            ("factoring_9", "چند اتحاد دیگر، تجزیه و کاربردها", "More identities and factoring"),
            ("linear_inequalities", "نابرابری‌ها و نامعادله‌ها", "Inequalities"),
        )),
        ("خط و معادله‌های خطی", "Lines and linear equations", (
            ("line_equation", "معادله‌ی خط", "The equation of a line"),
            ("slope_intercept", "شیب خط و عرض از مبدأ", "Slope and intercept"),
            ("linear_systems", "دستگاه معادله‌های خطی", "Systems of linear equations"),
        )),
        ("عبارت‌های گویا", "Rational expressions", (
            ("rational_expressions", "معرفی و ساده کردن عبارت‌های گویا", "Simplifying rational expressions"),
            ("rational_expr_ops", "محاسبات عبارت‌های گویا", "Operations on rational expressions"),
            ("polynomial_division", "تقسیم چندجمله‌ای‌ها", "Dividing polynomials"),
        )),
        ("حجم و مساحت", "Volume and area", (
            ("solids_9", "حجم و مساحت شکل‌های فضایی", "Volume and area of solids"),
            ("sphere", "حجم و مساحت کره", "Volume and area of a sphere"),
            ("pyramid_cone", "حجم هرم و مخروط", "Volume of pyramids and cones"),
        )),
    )),
    ("riazi1", "g10", None, "ریاضی ۱", "Math 1", (
        ("مجموعه، الگو و دنباله", "Sets, patterns and sequences", (
            ("finite_infinite_sets", "مجموعه‌های متناهی و نامتناهی", "Finite and infinite sets"),
            ("set_complement", "متمم یک مجموعه", "The complement of a set"),
            ("sequences", "الگو و دنباله", "Patterns and sequences"),
            ("arith_geo_sequences", "دنباله‌های حسابی و هندسی", "Arithmetic and geometric sequences"),
        )),
        ("مثلثات", "Trigonometry", (
            ("trig_ratios", "نسبت‌های مثلثاتی", "Trigonometric ratios"),
            ("unit_circle", "دایره‌ی مثلثاتی", "The unit circle"),
            ("trig_identities", "روابط بین نسبت‌های مثلثاتی", "Relations between the ratios"),
        )),
        ("توان‌های گویا و عبارت‌های جبری", "Rational exponents and algebraic expressions", (
            ("nth_roots", "ریشه‌ی nام", "nth roots"),
            ("rational_exponents", "توان‌های گویا", "Rational exponents"),
            ("factoring_10", "عبارت‌های جبری (اتحادها و تجزیه)", "Identities and factoring"),
        )),
        ("معادله‌ها و نامعادله‌ها", "Equations and inequalities", (
            ("quadratics", "معادله‌ی درجه دوم", "Quadratic equations"),
            ("parabola", "سهمی", "Parabolas"),
            ("sign_inequalities", "تعیین علامت و نامعادله", "Sign charts and inequalities"),
        )),
        ("تابع", "Functions", (
            ("function_concept", "مفهوم تابع و بازنمایی‌های آن", "Functions and their representations"),
            ("precalculus", "مقدار تابع", "Function values"),
            ("domain_range", "دامنه و برد تابع‌ها", "Domain and range"),
            ("function_kinds", "انواع تابع", "Kinds of functions"),
        )),
        ("شمارش، بدون شمردن", "Counting without counting", (
            ("counting", "شمارش", "Counting principles"),
            ("permutations", "جایگشت", "Permutations"),
            ("combinations", "ترکیب", "Combinations"),
        )),
        ("آمار و احتمال", "Statistics and probability", (
            ("probability_10", "احتمال یا اندازه‌گیری شانس", "Probability"),
            ("population_sample", "مقدمه‌ای بر علم آمار، جامعه و نمونه", "Statistics: population and sample"),
            ("variables", "متغیر و انواع آن", "Variables and their kinds"),
        )),
    )),
    ("hesaban1", "g11", "math", "حسابان ۱", "Hesaban 1", (
        ("جبر و معادله", "Algebra and equations", (
            ("sequence_sums", "مجموع جمله‌های دنباله‌های حسابی و هندسی", "Sums of arithmetic and geometric sequences"),
            "quadratics",
            ("rational_radical_eq", "معادله‌های گویا و گنگ", "Rational and radical equations"),
            ("absolute_value", "قدر مطلق و ویژگی‌های آن", "Absolute value"),
            ("analytic_geometry", "آشنایی با هندسه‌ی تحلیلی", "Analytic geometry"),
        )),
        ("تابع", "Functions", (
            ("function_kinds_11", "آشنایی با برخی از انواع تابع‌ها", "More kinds of functions"),
            ("inverse_functions", "وارون تابع و تابع یک‌به‌یک", "Inverse and one-to-one functions"),
            ("function_operations", "اعمال جبری روی تابع‌ها و ترکیب تابع‌ها", "Operations on functions and composition"),
        )),
        ("تابع‌های نمایی و لگاریتمی", "Exponential and logarithmic functions", (
            ("exponential_functions", "تابع نمایی و ویژگی‌های آن", "Exponential functions"),
            ("log_functions", "تابع لگاریتمی و ویژگی‌های آن", "Logarithmic functions"),
            ("log_rules", "ویژگی‌های لگاریتم و حل معادله‌های لگاریتمی", "Log rules and log equations"),
        )),
        ("مثلثات", "Trigonometry", (
            ("radians", "رادیان", "Radians"),
            ("special_angles", "نسبت‌های مثلثاتی برخی زاویه‌ها", "Ratios of special angles"),
            ("trig_functions", "تابع‌های مثلثاتی", "Trigonometric functions"),
            ("sum_difference", "نسبت‌های مثلثاتی مجموع و تفاضل دو زاویه", "Sum and difference formulas"),
        )),
        ("حد و پیوستگی", "Limits and continuity", (
            ("limit_concept", "مفهوم حد و فرایندهای حدی", "Limits"),
            ("one_sided_limits", "حدهای یک‌طرفه", "One-sided limits"),
            ("limit_rules", "قضیه‌های حد", "Limit rules"),
            ("rational_limits", "محاسبه‌ی حد تابع‌های کسری", "Limits of rational functions"),
            ("continuity", "پیوستگی", "Continuity"),
        )),
    )),
    ("riazi2", "g11", "exp", "ریاضی ۲", "Math 2", (
        ("هندسه‌ی تحلیلی و جبر", "Analytic geometry and algebra", (
            "analytic_geometry",
            "quadratics",
            ("quadratic_function", "تابع درجه دوم", "Quadratic functions"),
            "rational_radical_eq",
        )),
        ("هندسه", "Geometry", (
            ("constructions", "ترسیم‌های هندسی", "Geometric constructions"),
            ("thales", "استدلال و قضیه‌ی تالس", "Reasoning and Thales' theorem"),
            ("similar_triangles", "تشابه مثلث‌ها", "Similar triangles"),
        )),
        ("تابع", "Functions", (
            "function_kinds_11",
            "inverse_functions",
            "function_operations",
        )),
        ("مثلثات", "Trigonometry", (
            "radians",
            "special_angles",
            "trig_functions",
        )),
        ("تابع‌های نمایی و لگاریتمی", "Exponential and logarithmic functions", (
            "exponential_functions",
            "log_functions",
            "log_rules",
        )),
        ("حد و پیوستگی", "Limits and continuity", (
            "limit_concept",
            "one_sided_limits",
            "limit_rules",
            "continuity",
        )),
        ("آمار و احتمال", "Statistics and probability", (
            ("conditional_probability", "احتمال شرطی و پیشامدهای مستقل", "Conditional probability and independent events"),
            ("descriptive_stats", "آمار توصیفی: شاخص‌های مرکزی و پراکندگی", "Measures of centre and spread"),
        )),
    )),
    ("hesaban2", "g12", "math", "حسابان ۲", "Hesaban 2", (
        ("تابع", "Functions", (
            ("graph_transformations", "تبدیل نمودار تابع‌ها", "Transforming graphs"),
            ("cubic_monotonic", "تابع درجه سوم و تابع‌های یکنوا", "Cubic and monotonic functions"),
            ("polynomial_divisibility", "بخش‌پذیری و تقسیم", "Divisibility and division of polynomials"),
        )),
        ("مثلثات", "Trigonometry", (
            ("period_tangent", "تناوب و تانژانت", "Periodicity and tangent"),
            ("trig_equations", "معادله‌های مثلثاتی", "Trigonometric equations"),
        )),
        ("حدهای نامتناهی و حد در بی‌نهایت", "Infinite limits and limits at infinity", (
            ("infinite_limits", "حدهای نامتناهی", "Infinite limits"),
            ("limits_at_infinity", "حد در بی‌نهایت", "Limits at infinity"),
        )),
        ("مشتق", "Derivatives", (
            ("derivative_concept", "آشنایی با مفهوم مشتق", "The idea of the derivative"),
            ("calculus", "قاعده‌های مشتق‌گیری", "Rules of differentiation"),
            ("differentiability", "مشتق‌پذیری و پیوستگی", "Differentiability and continuity"),
            ("rate_of_change", "آهنگ متوسط تغییر و آهنگ لحظه‌ای تغییر", "Average and instantaneous rate of change"),
        )),
        ("کاربردهای مشتق", "Applications of derivatives", (
            ("extrema", "اکسترمم‌های تابع و تابع‌های صعودی و نزولی", "Extrema; increasing and decreasing functions"),
            ("concavity", "جهت تقعر نمودار و نقطه‌ی عطف", "Concavity and inflection points"),
            ("curve_sketching", "رسم نمودار تابع", "Sketching graphs"),
        )),
    )),
    ("riazi3", "g12", "exp", "ریاضی ۳", "Math 3", (
        ("تابع", "Functions", (
            ("polynomial_functions", "تابع‌های چندجمله‌ای", "Polynomial functions"),
            ("monotonic_functions", "تابع‌های صعودی و نزولی", "Increasing and decreasing functions"),
            ("function_composition", "ترکیب تابع‌ها", "Composition of functions"),
        )),
        ("مثلثات", "Trigonometry", (
            "period_tangent",
            "trig_equations",
        )),
        ("حدهای نامتناهی و حد در بی‌نهایت", "Infinite limits and limits at infinity", (
            "infinite_limits",
            "limits_at_infinity",
        )),
        ("مشتق", "Derivatives", (
            "derivative_concept",
            "calculus",
            "differentiability",
            "rate_of_change",
        )),
        ("کاربرد مشتق", "Applications of derivatives", (
            "extrema",
            ("optimization", "بهینه‌سازی", "Optimisation"),
        )),
        ("هندسه", "Geometry", (
            ("visual_thinking", "تفکر تجسمی", "Visual thinking (solids and cross-sections)"),
            ("conic_sections", "آشنایی با مقطع‌های مخروطی (دایره، بیضی، سهمی)", "Conic sections"),
        )),
        ("احتمال", "Probability", (
            "conditional_probability",
            ("total_probability", "قانون احتمال کل", "The law of total probability"),
        )),
    )),
    ("omumi1", "uni", None, "ریاضی عمومی ۱", "Calculus 1", (
        ("حد و پیوستگی", "Limits and continuity", (
            ("uni_limits", "حد و قضیه‌های آن", "Limits and limit laws"),
            ("uni_continuity", "پیوستگی", "Continuity"),
        )),
        ("مشتق", "Derivatives", (
            ("uni_derivative_def", "تعریف مشتق", "The definition of the derivative"),
            "calculus",
            ("chain_rule", "قاعده‌ی زنجیره‌ای", "The chain rule"),
            ("elementary_derivatives", "مشتق تابع‌های مثلثاتی، نمایی و لگاریتمی", "Derivatives of trig, exponential and log functions"),
            ("implicit_diff", "مشتق ضمنی", "Implicit differentiation"),
        )),
        ("کاربرد مشتق", "Applications of derivatives", (
            ("mean_value_theorem", "قضیه‌ی مقدار میانگین", "The mean value theorem"),
            ("uni_extrema", "اکسترمم و رسم نمودار", "Extrema and curve sketching"),
            ("lhopital", "قاعده‌ی هوپیتال", "L'Hôpital's rule"),
            ("uni_optimization", "بهینه‌سازی", "Optimisation"),
        )),
        ("انتگرال", "Integrals", (
            ("antiderivatives", "تابع اولیه و انتگرال نامعین", "Antiderivatives"),
            ("definite_integral", "مجموع ریمان و انتگرال معین", "Riemann sums and the definite integral"),
            ("fundamental_theorem", "قضیه‌ی اساسی حساب دیفرانسیل و انتگرال", "The fundamental theorem of calculus"),
        )),
        ("روش‌های انتگرال‌گیری", "Integration techniques", (
            ("substitution", "تغییر متغیر", "Substitution"),
            ("by_parts", "انتگرال‌گیری جزءبه‌جزء", "Integration by parts"),
            ("trig_integrals", "انتگرال‌های مثلثاتی و جانشانی مثلثاتی", "Trigonometric integrals and substitution"),
            ("partial_fractions", "کسرهای جزئی", "Partial fractions"),
        )),
        ("کاربرد انتگرال", "Applications of integrals", (
            ("area_between", "مساحت بین دو منحنی", "Area between curves"),
            ("volume_revolution", "حجم جسم دوار", "Volumes of revolution"),
            ("arc_length", "طول قوس", "Arc length"),
        )),
        ("دنباله و سری", "Sequences and series", (
            ("uni_sequences", "دنباله‌ها", "Sequences"),
            ("series_tests", "سری‌ها و آزمون‌های همگرایی", "Series and convergence tests"),
            ("power_series", "سری توانی و سری تیلور", "Power series and Taylor series"),
        )),
    )),
    ("omumi2", "uni", None, "ریاضی عمومی ۲", "Calculus 2", (
        ("بردار و هندسه‌ی فضایی", "Vectors and the geometry of space", (
            ("space_vectors", "بردار در فضا", "Vectors in space"),
            ("dot_cross_product", "ضرب داخلی و ضرب خارجی", "Dot and cross products"),
            ("lines_planes", "خط و صفحه در فضا", "Lines and planes in space"),
            ("quadric_surfaces", "رویه‌های درجه دوم", "Quadric surfaces"),
            ("cyl_sph_coords", "مختصات استوانه‌ای و کروی", "Cylindrical and spherical coordinates"),
        )),
        ("ماتریس و دستگاه معادله‌های خطی", "Matrices and linear systems", (
            ("matrices_determinants", "ماتریس و دترمینان", "Matrices and determinants"),
            ("matrix_linear_systems", "دستگاه معادله‌های خطی و روش حذفی گاوس", "Linear systems and Gaussian elimination"),
            ("eigenvalues", "مقدار ویژه و بردار ویژه", "Eigenvalues and eigenvectors"),
        )),
        ("تابع‌های برداری", "Vector functions", (
            ("space_curves", "منحنی‌های فضایی و تابع‌های برداری", "Space curves and vector functions"),
            ("vector_function_calc", "مشتق و انتگرال تابع برداری (سرعت و شتاب)", "Derivatives and integrals of vector functions"),
            ("space_arc_length", "طول قوس در فضا", "Arc length in space"),
            ("curvature_tnb", "انحنا و بردارهای یکه‌ی مماس، قائم و دوقائم", "Curvature and the unit tangent, normal and binormal"),
        )),
        ("تابع‌های چندمتغیره", "Functions of several variables", (
            ("multivar_functions", "دامنه و نمودار", "Domains and graphs"),
            ("multivar_limits", "حد و پیوستگی", "Limits and continuity"),
            ("partial_derivatives", "مشتق جزئی", "Partial derivatives"),
            ("multivar_chain_rule", "قاعده‌ی زنجیره‌ای", "The chain rule"),
            ("gradient", "مشتق جهتی و گرادیان", "Directional derivatives and the gradient"),
            ("tangent_planes", "صفحه‌ی مماس و تقریب خطی", "Tangent planes and linear approximation"),
            ("multivar_extrema", "اکسترمم و ضریب‌های لاگرانژ", "Extrema and Lagrange multipliers"),
        )),
        ("انتگرال‌های چندگانه", "Multiple integrals", (
            ("double_integrals", "انتگرال دوگانه", "Double integrals"),
            ("order_of_integration", "تعویض ترتیب انتگرال‌گیری", "Changing the order of integration"),
            ("polar_double_integrals", "انتگرال دوگانه در مختصات قطبی", "Double integrals in polar coordinates"),
            ("triple_integrals", "انتگرال سه‌گانه", "Triple integrals"),
            ("cyl_sph_integrals", "انتگرال سه‌گانه در مختصات استوانه‌ای و کروی", "Triple integrals in cylindrical and spherical coordinates"),
            ("jacobian", "تغییر متغیر و ژاکوبی", "Change of variables and the Jacobian"),
            ("multiple_integral_apps", "کاربردها (مساحت، حجم، جرم و مرکز جرم)", "Applications: area, volume, mass, centre of mass"),
        )),
        ("آنالیز برداری", "Vector calculus", (
            ("vector_fields", "میدان برداری", "Vector fields"),
            ("line_integrals", "انتگرال خط", "Line integrals"),
            ("conservative_fields", "میدان پایستار و تابع پتانسیل", "Conservative fields and potential functions"),
            ("greens_theorem", "قضیه‌ی گرین", "Green's theorem"),
            ("surface_integrals", "انتگرال سطح", "Surface integrals"),
            ("divergence_theorem", "قضیه‌ی دیورژانس", "The divergence theorem"),
            ("stokes_theorem", "قضیه‌ی استوکس", "Stokes' theorem"),
        )),
    )),
    ("ode", "uni", None, "معادلات دیفرانسیل", "Differential equations", (
        ("مفهوم‌های مقدماتی", "Basic ideas", (
            ("ode_classification", "دسته‌بندی معادله‌های دیفرانسیل: مرتبه و خطی بودن", "Classifying equations: order and linearity"),
            ("ode_solutions", "جواب عمومی و جواب خصوصی", "General and particular solutions"),
            ("initial_value_problems", "مسئله‌ی مقدار اولیه", "Initial value problems"),
        )),
        ("معادله‌های مرتبه‌ی اول", "First-order equations", (
            ("separable_eq", "معادله‌های جدایی‌پذیر", "Separable equations"),
            ("homogeneous_first_order", "معادله‌های همگن", "Homogeneous equations"),
            ("linear_first_order", "معادله‌ی خطی مرتبه‌ی اول", "Linear first-order equations"),
            ("exact_eq", "معادله‌های کامل و عامل انتگرال‌ساز", "Exact equations and integrating factors"),
            ("bernoulli_eq", "معادله‌ی برنولی", "Bernoulli equations"),
            ("riccati_eq", "معادله‌ی ریکاتی", "Riccati equations"),
            ("first_order_apps", "کاربردها (رشد و زوال، سرمایش، مسیرهای قائم)", "Applications: growth and decay, cooling, orthogonal trajectories"),
        )),
        ("معادله‌های خطی مرتبه‌ی دوم و بالاتر", "Linear equations of second and higher order", (
            ("wronskian", "وابستگی خطی و رونسکین", "Linear independence and the Wronskian"),
            ("reduction_of_order", "کاهش مرتبه", "Reduction of order"),
            ("characteristic_eq", "ضریب‌های ثابت و معادله‌ی مشخصه", "Constant coefficients and the characteristic equation"),
            ("undetermined_coeffs", "روش ضریب‌های نامعین", "Undetermined coefficients"),
            ("variation_of_params", "روش تغییر پارامتر", "Variation of parameters"),
            ("cauchy_euler", "معادله‌ی اویلر–کوشی", "Cauchy–Euler equations"),
            ("second_order_apps", "کاربردها (ارتعاش، مدار RLC)", "Applications: vibrations and RLC circuits"),
        )),
        ("جواب سری", "Series solutions", (
            "power_series",
            ("ordinary_points", "جواب سری حول نقطه‌ی عادی", "Series solutions about ordinary points"),
            ("frobenius", "نقطه‌ی تکین منظم و روش فروبنیوس", "Regular singular points and the Frobenius method"),
            ("bessel_legendre", "معادله‌های بسل و لژاندر", "Bessel and Legendre equations"),
        )),
        ("تبدیل لاپلاس", "The Laplace transform", (
            ("laplace_basics", "تعریف و ویژگی‌های تبدیل لاپلاس", "Definition and properties"),
            ("inverse_laplace", "تبدیل لاپلاس معکوس", "The inverse transform"),
            ("laplace_ivp", "حل مسئله‌ی مقدار اولیه با تبدیل لاپلاس", "Solving initial value problems"),
            ("step_impulse", "تابع پله‌ای و تابع ضربه", "Step and impulse functions"),
            ("convolution", "کانولوشن", "Convolution"),
        )),
        ("دستگاه معادله‌های دیفرانسیل خطی", "Systems of linear differential equations", (
            ("elimination_systems", "روش حذفی", "The elimination method"),
            "eigenvalues",
            ("matrix_method_systems", "روش ماتریسی", "The matrix method"),
        )),
    )),
    ("engmath", "uni", None, "ریاضیات مهندسی", "Engineering mathematics", (
        ("سری فوریه", "Fourier series", (
            ("periodic_functions", "تابع‌های متناوب", "Periodic functions"),
            ("fourier_series", "سری فوریه", "Fourier series"),
            ("half_range", "سری‌های سینوسی و کسینوسی (بسط نیم‌دامنه)", "Sine and cosine series (half-range expansions)"),
        )),
        ("انتگرال و تبدیل فوریه", "The Fourier integral and transform", (
            ("fourier_integral", "انتگرال فوریه", "The Fourier integral"),
            ("fourier_transform", "تبدیل فوریه و ویژگی‌های آن", "The Fourier transform and its properties"),
        )),
        ("معادله‌های با مشتق‌های جزئی", "Partial differential equations", (
            ("pde_basics", "مفهوم‌های مقدماتی و دسته‌بندی", "Basic ideas and classification"),
            ("separation_of_variables", "روش جداسازی متغیرها", "Separation of variables"),
            ("wave_equation", "معادله‌ی موج", "The wave equation"),
            ("heat_equation", "معادله‌ی گرما", "The heat equation"),
            ("laplace_equation", "معادله‌ی لاپلاس", "Laplace's equation"),
        )),
        ("تابع‌های مختلط", "Complex functions", (
            ("complex_numbers", "یادآوری عددهای مختلط", "Complex numbers (review)"),
            ("analytic_functions", "تابع تحلیلی", "Analytic functions"),
            ("cauchy_riemann", "معادله‌های کوشی–ریمان", "The Cauchy–Riemann equations"),
            ("elementary_complex", "تابع‌های مقدماتی مختلط (نمایی، لگاریتمی، مثلثاتی)", "Elementary complex functions"),
        )),
        ("انتگرال مختلط", "Complex integration", (
            ("complex_line_integrals", "انتگرال خط مختلط", "Complex line integrals"),
            ("cauchy_theorem", "قضیه‌ی کوشی", "Cauchy's theorem"),
            ("cauchy_integral_formula", "فرمول انتگرال کوشی", "Cauchy's integral formula"),
        )),
        ("سری‌های مختلط", "Complex series", (
            ("complex_power_series", "سری توانی مختلط", "Complex power series"),
            ("laurent_series", "سری تیلور و سری لوران", "Taylor and Laurent series"),
            ("singularities", "نقطه‌های تکین و صفرها", "Singularities and zeros"),
        )),
        ("مانده‌ها", "Residues", (
            ("residue_theorem", "قضیه‌ی مانده", "The residue theorem"),
            ("real_integrals_residues", "محاسبه‌ی انتگرال‌های حقیقی با مانده", "Real integrals by residues"),
        )),
        ("نگاشت همدیس", "Conformal mapping", (
            ("elementary_mappings", "نگاشت‌های مقدماتی (خطی، وارون، کسری خطی)", "Elementary mappings (linear, inversion, Möbius)"),
            ("conformal_apps", "کاربردهای نگاشت همدیس", "Applications of conformal mapping"),
        )),
    )),
)


# ------------------------------------------------------------
# The map, built from BOOKS_DATA
# ------------------------------------------------------------

def _names(fa: str, en: str) -> Dict[str, str]:
    return {"fa": fa, "en": en}


@dataclass(frozen=True)
class Topic:
    id: str
    names: Dict[str, str]


@dataclass(frozen=True)
class Chapter:
    id: str
    book: str
    number: int
    names: Dict[str, str]
    topics: Tuple[str, ...]


@dataclass(frozen=True)
class Book:
    id: str
    grade: str
    stream: Optional[str]  # None: every stream of the grade (or a grade without streams)
    names: Dict[str, str]
    chapters: Tuple[str, ...]


def _build():
    topics: Dict[str, Topic] = {}
    chapters: Dict[str, Chapter] = {}
    books: Dict[str, Book] = {}
    places: Dict[str, List[str]] = {}
    for book_id, grade, stream, fa, en, chapter_rows in BOOKS_DATA:
        chapter_ids = []
        for number, (chapter_fa, chapter_en, topic_rows) in enumerate(chapter_rows, 1):
            chapter_id = f"{book_id}_{number}"
            topic_ids = []
            for row in topic_rows:
                if isinstance(row, str):
                    topic_id = row
                else:
                    topic_id, topic_fa, topic_en = row
                    if topic_id in topics:
                        raise RuntimeError(f"Topic {topic_id!r} is defined twice; later places use its id alone.")
                    topics[topic_id] = Topic(topic_id, _names(topic_fa, topic_en))
                if topic_id in topic_ids:
                    raise RuntimeError(f"Topic {topic_id!r} is twice in {chapter_id}.")
                topic_ids.append(topic_id)
                places.setdefault(topic_id, []).append(chapter_id)
            chapters[chapter_id] = Chapter(chapter_id, book_id, number, _names(chapter_fa, chapter_en), tuple(topic_ids))
            chapter_ids.append(chapter_id)
        if book_id in books:
            raise RuntimeError(f"Book {book_id!r} is defined twice.")
        books[book_id] = Book(book_id, grade, stream, _names(fa, en), tuple(chapter_ids))
    return topics, chapters, books, {topic: tuple(ids) for topic, ids in places.items()}


TOPICS, CHAPTERS, BOOKS, PLACES = _build()


def _check() -> None:
    """The map's rules (tests/test_curriculum.py checks them too). A mistake stops the bot at startup."""
    for topic_id, chapter_ids in PLACES.items():
        if topic_id not in TOPICS:
            raise RuntimeError(f"Topic {topic_id!r} is used before it is defined (in {chapter_ids[0]}).")
    for topic_id in TOPICS:
        if not TOPIC_ID.match(topic_id) or topic_id in RESERVED_IDS:
            raise RuntimeError(f"Bad topic id: {topic_id!r}")
    for chapter in CHAPTERS.values():
        if not chapter.topics:
            raise RuntimeError(f"Chapter {chapter.id} has no topics.")
    for _, topic in TOPIC_MODULES:
        if topic not in PLACES:
            raise RuntimeError(f"Practice topic {topic!r} isn't placed in any chapter.")
    for book in BOOKS.values():
        if book.grade not in GRADES or (book.stream is not None and book.stream not in STREAMS):
            raise RuntimeError(f"Book {book.id!r}: unknown grade or stream.")
    for choice in CHOICES:
        if not books_for(*split_choice(choice)):
            raise RuntimeError(f"No book for {choice!r}.")
    for item in [*TOPICS.values(), *CHAPTERS.values(), *BOOKS.values()]:
        if not all(item.names.get(lang, "").strip() for lang in ("fa", "en")):
            raise RuntimeError(f"{item.id!r} needs a name in both languages.")


# ------------------------------------------------------------
# Looking things up
# ------------------------------------------------------------

def books_for(grade: str, stream: Optional[str] = None) -> List[Book]:
    """The grade's books in study order. For 11th and 12th, the stream's (math-physics when none is given)."""
    if grade in STREAM_GRADES:
        stream = stream or "math"
    return [book for book in BOOKS.values() if book.grade == grade and book.stream in (None, stream)]


def has_practice(topic: str) -> bool:
    return topic in TOPIC_LEVEL


def practice_topics(grade: str, stream: Optional[str] = None) -> List[str]:
    """The topics with practice in the grade's books, in the books' order, each once."""
    found: List[str] = []
    for book in books_for(grade, stream):
        for chapter_id in book.chapters:
            found += [topic for topic in CHAPTERS[chapter_id].topics if has_practice(topic) and topic not in found]
    return found


def is_level(place: str) -> bool:
    return place in LEVEL_GRADE


def place_topics(place: str) -> List[str]:
    """The practice topics a student's lists show: their grade's, in the book's order; before they gave their grade,
    or in a grade with none yet, their level's (the lists from before grades)."""
    if is_level(place):
        return topics_for_level(place)
    grade, stream = split_choice(place)
    return practice_topics(grade, stream) or topics_for_level(GRADE_LEVEL[grade])


def topic_mastery(mastery: Dict, topic: str) -> Dict:
    """The student's mastery entry for a topic (get_mastery's), {} when not started. Keyed by the topic's home level."""
    return mastery.get((TOPIC_LEVEL.get(topic, ""), topic)) or {}


def weakest(place: str, mastery: Dict) -> str:
    """The place's practice topic with the lowest mastery (not started counts as 0%; ties: the first)."""
    return min(place_topics(place), key=lambda topic: topic_mastery(mastery, topic).get("mastery", 0.0))


def chapter_book(chapter_id: str) -> Book:
    return BOOKS[CHAPTERS[chapter_id].book]


# ------------------------------------------------------------
# Names
# ------------------------------------------------------------

def _lang(lang: str) -> str:
    return "fa" if lang == "fa" else "en"


def topic_name(lang: str, topic: str) -> str:
    entry = TOPICS.get(topic)
    if entry:
        return entry.names[_lang(lang)]
    if topic in DEMO_NAMES:  # an admin's demonstration question (demo.py)
        return DEMO_NAMES[topic][0 if lang == "fa" else 1]
    return topic


def chapter_name(lang: str, chapter_id: str) -> str:
    return CHAPTERS[chapter_id].names[_lang(lang)]


def book_name(lang: str, book_id: str) -> str:
    return BOOKS[book_id].names[_lang(lang)]


def grade_name(lang: str, grade: str) -> str:
    return GRADE_NAMES[grade][0 if lang == "fa" else 1]


def choice_name(lang: str, choice: str) -> str:
    return CHOICE_NAMES[choice][0 if lang == "fa" else 1]


def place_label(lang: str, place: str) -> str:
    """A student's place for a first line: the grade choice ("یازدهم ریاضی"), or before grades, the level."""
    return level_label(lang, place) if is_level(place) else choice_name(lang, place)


def chapter_number(lang: str, chapter_id: str) -> str:
    return local_digits(lang, CHAPTERS[chapter_id].number)


def chapter_place(lang: str, chapter_id: str) -> str:
    """Where a chapter is: "دوازدهم · حسابان ۲ · فصل ۴" (the book tells the stream)."""
    book = chapter_book(chapter_id)
    return t(lang, "curriculum.place", grade=grade_name(lang, book.grade), book=book_name(lang, book.id),
             number=chapter_number(lang, chapter_id))


# ------------------------------------------------------------
# 🔎 Search: spelling differences folded the same way on the server and in the page
# ------------------------------------------------------------

# Letters written two ways (Arabic and Persian keyboards), and digits in any style.
FOLD_MAP = {
    "ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و",
    **{chr(0x06F0 + n): str(n) for n in range(10)},  # Persian digits
    **{chr(0x0660 + n): str(n) for n in range(10)},  # Arabic-Indic digits
}
# Dropped: short vowels and other marks (hamza above «ٔ» too), tatweel, the Arabic letter mark, bidi isolates.
FOLD_DROP = "[ً-ٰٟـ؜⁦-⁩]"
# Between words: spaces, the half-space and other joiners and direction marks, punctuation.
FOLD_SPLIT = "[\\s‌‍‎‏،؛.,;:!?/()\\[\\]«»\"'_-]+"
# A query word with one of these endings also matches its stem («مشتق‌ها» finds مشتق); these alone are ignored.
SUFFIXES = ("های", "ها")
STOP_WORDS = ("ها", "های", "و")
MAX_HITS = 30

_DROP = re.compile(FOLD_DROP)
_SPLIT = re.compile(FOLD_SPLIT)


def fold(text: str) -> str:
    """A name or a query word as search compares it: one spelling, no marks, no spaces."""
    text = "".join(FOLD_MAP.get(char, char) for char in (text or "").lower())
    return _SPLIT.sub("", _DROP.sub("", text))


def query_words(query: str) -> List[str]:
    words = [fold(part) for part in _SPLIT.split((query or "").lower())]
    return [word for word in words if len(word) > 1 and word not in STOP_WORDS]


def matches(words: List[str], folded_name: str) -> bool:
    """Every word is somewhere in the name, or its stem is (a word with one of SUFFIXES)."""
    def found(word: str) -> bool:
        if word in folded_name:
            return True
        return any(word.endswith(end) and len(word) - len(end) > 1 and word[:-len(end)] in folded_name for end in SUFFIXES)
    return bool(words) and all(found(word) for word in words)


def search(lang: str, query: str, place: Optional[str] = None) -> List[Tuple[str, Optional[str]]]:
    """The hits the page would show, as (chapter, topic or None), in the index's order. For tests and the page's rules."""
    words = query_words(query)
    hits: List[Tuple[str, Optional[str]]] = []
    for chapter_id in index_order(place):
        if matches(words, fold(chapter_name(lang, chapter_id))):
            hits.append((chapter_id, None))
        hits += [(chapter_id, topic) for topic in CHAPTERS[chapter_id].topics if matches(words, fold(topic_name(lang, topic)))]
    return hits[:MAX_HITS]


def index_order(place: Optional[str]) -> List[str]:
    """Every chapter: the student's own books first, then the book order (7th → university)."""
    own: List[str] = []
    if place and not is_level(place):
        grade, stream = split_choice(place)
        own = [chapter for book in books_for(grade, stream) for chapter in book.chapters]
    return own + [chapter for chapter in CHAPTERS if chapter not in own]


def search_index(lang: str, place: Optional[str] = None) -> Dict:
    """Everything the page's search needs, once: the folding rules, every chapter with its place, every topic place.

    Compact lists (the size budget): chapters [id, name, place, own (1/0)], topics [id, name, chapter index,
    practice (1/0)]."""
    order = index_order(place)
    own = set()
    if place and not is_level(place):
        own = {chapter for book in books_for(*split_choice(place)) for chapter in book.chapters}
    chapters = [[chapter, chapter_name(lang, chapter), chapter_place(lang, chapter), int(chapter in own)] for chapter in order]
    topics = [[topic, topic_name(lang, topic), i, int(has_practice(topic))]
              for i, chapter in enumerate(order) for topic in CHAPTERS[chapter].topics]
    return {
        "fold": {"map": FOLD_MAP, "drop": FOLD_DROP, "split": FOLD_SPLIT, "suffixes": list(SUFFIXES),
                 "stop": list(STOP_WORDS), "max": MAX_HITS},
        "chapters": chapters,
        "topics": topics,
    }


# ------------------------------------------------------------
# 🧑‍🏫 The tutor's prompt
# ------------------------------------------------------------

def student_line(place: str) -> str:
    """The prompt's line about the student."""
    if is_level(place):
        return f"Student level: {place.replace('_', ' ').title()}."
    grade, stream = split_choice(place)
    if grade == "uni":
        return "Student: university (Iranian university math courses)."
    text = f"Student: grade {grade[1:]}"
    if stream:
        text += f", {STREAM_NAMES[stream][1]} stream"
    return text + " (Iranian school curriculum)."


def topic_places(topic: str, place: Optional[str] = None) -> List[str]:
    """The topic's chapters, the student's own books first."""
    order = index_order(place)
    return sorted(PLACES.get(topic, ()), key=order.index)


def topic_line(topic: str, place: Optional[str] = None) -> Optional[str]:
    """The prompt's topic line for a topic of the map, or None (e.g. "math", "solve")."""
    if topic not in TOPICS:
        return None
    where = []
    for chapter_id in topic_places(topic, place):
        book = chapter_book(chapter_id)
        where.append(f"{book.names['en']} ({book.names['fa']}), chapter {CHAPTERS[chapter_id].number} "
                     f"\"{CHAPTERS[chapter_id].names['en']}\"")
    names = TOPICS[topic].names
    return f"Topic: {names['en']} ({names['fa']}), in " + "; also in ".join(where) + "."


# Every memory topic the Math tutor may write to: "math" (the general tutor, Solve's Explain) and every topic of the
# map (the old /math_newchat clears them all; the app's 🧹 and the chat's Settings clear every topic anyway).
MEMORY_TOPICS = ("math",) + tuple(sorted(TOPICS))

TEXTBOOK_RULE = ("Teach this topic the way the student's textbook does at this grade, and don't rely on what the "
                 "student hasn't learnt yet.")


_check()
