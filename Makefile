.PHONY: install test lab ch08 ch09 ch10 ch11 ch15
install:
	pip install -e ".[dev,lab]"
test:
	pytest -q
lab:
	python -m westbrook_kit.ch01
	python -m westbrook_kit.ch01_exercises
	python -m westbrook_kit.ch02
	python -m westbrook_kit.ch02_exercises
	python -m westbrook_kit.ch03
	python -m westbrook_kit.ch03_exercises
	python -m westbrook_kit.ch04
	python -m westbrook_kit.ch04_exercises
	python -m westbrook_kit.ch05
	python -m westbrook_kit.ch05_exercises
	python -m westbrook_kit.ch06
	python -m westbrook_kit.ch06_exercises
	python -m westbrook_kit.ch07
	python -m westbrook_kit.ch07_exercises
	python -m westbrook_kit.ch08
	python -m westbrook_kit.ch08_exercises
	python -m westbrook_kit.ch09
	python -m westbrook_kit.ch09_exercises
	python -m westbrook_kit.ch10
	python -m westbrook_kit.ch10_exercises
	python -m westbrook_kit.ch11
	python -m westbrook_kit.ch11_exercises
	python -m westbrook_kit.ch12
	python -m westbrook_kit.ch12_exercises
	python -m westbrook_kit.propose12
	python -m westbrook_kit.ch13
	python -m westbrook_kit.ch13_exercises
	python -m westbrook_kit.ch14
	python -m westbrook_kit.ch14_exercises
	python -m westbrook_kit.ch15
	python -m westbrook_kit.ch15_exercises
ch08:
	python -m westbrook_kit.ch08
	python -m westbrook_kit.ch08_exercises
	pytest -q tests/test_ch08.py
ch09:
	python -m westbrook_kit.ch09
	python -m westbrook_kit.ch09_exercises
	pytest -q tests/test_ch09.py
ch10:
	python -m westbrook_kit.ch10
	python -m westbrook_kit.ch10_exercises
	pytest -q tests/test_ch10.py
ch11:
	python -m westbrook_kit.ch11
	python -m westbrook_kit.ch11_exercises
	pytest -q tests/test_ch11.py
ch12:
	python -m westbrook_kit.ch12
	python -m westbrook_kit.ch12_exercises
	python -m westbrook_kit.propose12
	pytest -q tests/test_ch12.py tests/test_ch12_propose.py
ch13:
	python -m westbrook_kit.ch13
	python -m westbrook_kit.ch13_exercises
	pytest -q tests/test_ch13.py
ch14:
	python -m westbrook_kit.ch14
	python -m westbrook_kit.ch14_exercises
	pytest -q tests/test_ch14.py
ch15:
	python -m westbrook_kit.ch15
	python -m westbrook_kit.ch15_exercises
	pytest -q tests/test_ch15.py
ch16:
	python -m westbrook_kit.ch16
	python -m westbrook_kit.ch16_exercises
	pytest -q tests/test_ch16.py
ch17:
	python -m westbrook_kit.ch17
	python -m westbrook_kit.ch17_exercises
	pytest -q tests/test_ch17.py
ch18:
	python -m westbrook_kit.ch18
	python -m westbrook_kit.ch18_exercises
	pytest -q tests/test_ch18.py
ch19:
	python -m westbrook_kit.ch19
	python -m westbrook_kit.ch19_exercises
	pytest -q tests/test_ch19.py
ch20:
	python -m westbrook_kit.ch20
	python -m westbrook_kit.ch20_exercises
	pytest -q tests/test_ch20.py
ch21:
	python -m westbrook_kit.ch21
	python -m westbrook_kit.ch21_exercises
	pytest -q tests/test_ch21.py
ch22:
	python -m westbrook_kit.ch22
	python -m westbrook_kit.ch22_exercises
	pytest -q tests/test_ch22.py
ch23:
	python -m westbrook_kit.ch23
	python -m westbrook_kit.ch23_exercises
	python -m westbrook_kit.semantic23
	pytest -q tests/test_ch23.py tests/test_ch23_semantic.py
ch24:
	python -m westbrook_kit.ch24
	python -m westbrook_kit.ch24_exercises
	pytest -q tests/test_ch24.py
ch25:
	python -m westbrook_kit.ch25
	python -m westbrook_kit.ch25_exercises
	pytest -q tests/test_ch25.py
ch26:
	python -m westbrook_kit.ch26
	python -m westbrook_kit.ch26_exercises
	pytest -q tests/test_ch26.py
ch27:
	python -m westbrook_kit.ch27
	python -m westbrook_kit.ch27_exercises
	python -m westbrook_kit.memory27
	pytest -q tests/test_ch27.py tests/test_ch27_memory.py

ch28:
	python -m westbrook_kit.ch28
	python -m westbrook_kit.ch28_exercises
	python -m westbrook_kit.ontology28
	pytest -q tests/test_ch28.py tests/test_ch28_ontology.py

ch29:
	python -m westbrook_kit.ch29
	python -m westbrook_kit.ch29_exercises
	pytest -q tests/test_ch29.py

ch30:
	python -m westbrook_kit.ch30
	python -m westbrook_kit.ch30_exercises
	pytest -q tests/test_ch30.py

ch31:
	python -m westbrook_kit.ch31
	python -m westbrook_kit.ch31_exercises
	pytest -q tests/test_ch31.py

ch32:
	python -m westbrook_kit.ch32
	python -m westbrook_kit.ch32_exercises
	pytest -q tests/test_ch32.py

ch33:
	python -m westbrook_kit.ch33
	python -m westbrook_kit.ch33_exercises
	pytest -q tests/test_ch33.py

ch34:
	python -m westbrook_kit.ch34
	python -m westbrook_kit.ch34_exercises
	pytest -q tests/test_ch34.py

ch35:
	python -m westbrook_kit.ch35
	python -m westbrook_kit.ch35_exercises
	pytest -q tests/test_ch35.py

ch36:
	python -m westbrook_kit.ch36
	python -m westbrook_kit.ch36_exercises
	pytest -q tests/test_ch36.py

ch37:
	python -m westbrook_kit.ch37
	python -m westbrook_kit.ch37_exercises
	pytest -q tests/test_ch37.py

ch38:
	python -m westbrook_kit.ch38
	python -m westbrook_kit.ch38_exercises
	pytest -q tests/test_ch38.py

ch39:
	python -m westbrook_kit.ch39
	python -m westbrook_kit.ch39_exercises
	pytest -q tests/test_ch39.py


ch40:
	python -m westbrook_kit.ch40
	python -m westbrook_kit.ch40_exercises
	pytest -q tests/test_ch40.py

ch41:
	python -m westbrook_kit.ch41
	python -m westbrook_kit.ch41_exercises
	pytest -q tests/test_ch41.py

ch42:
	python -m westbrook_kit.ch42
	python -m westbrook_kit.ch42_exercises
	pytest -q tests/test_ch42.py

ch43:
	python -m westbrook_kit.ch43
	python -m westbrook_kit.ch43_exercises
	pytest -q tests/test_ch43.py

ch44:
	python -m westbrook_kit.ch44
	python -m westbrook_kit.ch44_exercises
	pytest -q tests/test_ch44.py

ch45:
	python -m westbrook_kit.ch45
	python -m westbrook_kit.ch45_exercises
	pytest -q tests/test_ch45.py

ch46:
	python -m westbrook_kit.ch46
	python -m westbrook_kit.ch46_exercises
	pytest -q tests/test_ch46.py

ch47:
	python -m westbrook_kit.ch47
	python -m westbrook_kit.ch47_exercises
	pytest -q tests/test_ch47.py

ch48:
	python -m westbrook_kit.ch48
	python -m westbrook_kit.ch48_exercises
	pytest -q tests/test_ch48.py

ch49:
	python -m westbrook_kit.ch49
	python -m westbrook_kit.ch49_exercises
	pytest -q tests/test_ch49.py

ch50:
	python -m westbrook_kit.ch50
	python -m westbrook_kit.ch50_exercises
	pytest -q tests/test_ch50.py

ch51:
	python -m westbrook_kit.ch51
	python -m westbrook_kit.ch51_exercises
	pytest -q tests/test_ch51.py

ch52:
	python -m westbrook_kit.ch52
	python -m westbrook_kit.ch52_exercises
	pytest -q tests/test_ch52.py

ch53:
	python -m westbrook_kit.ch53
	python -m westbrook_kit.ch53_exercises
	pytest -q tests/test_ch53.py

ch54:
	python -m westbrook_kit.ch54
	python -m westbrook_kit.ch54_exercises
	pytest -q tests/test_ch54.py

ch55:
	python -m westbrook_kit.ch55
	python -m westbrook_kit.ch55_exercises
	pytest -q tests/test_ch55.py

ch56:
	python -m westbrook_kit.ch56
	python -m westbrook_kit.ch56_exercises
	pytest -q tests/test_ch56.py

ch57:
	python -m westbrook_kit.ch57
	python -m westbrook_kit.ch57_exercises
	pytest -q tests/test_ch57.py
