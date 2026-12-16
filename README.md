# MSql
MSql is a text editor designed to connect to Oracle databases and execute SQL/PL-SQL code.

It is written in Python (version 3.13.7).

The "compile" folder contains the scripts for creating the Windows executable using pyinstaller. 
However, it is currently executable and adapted for Linux, but without an installation script.

File structure:
- compile: the source for compile program in MS Windows OS with Pyinstaller
- source:
	- help: the program help	
	- qtdesigner: the user interface (the .bat file convert the .ui file in .py file)
		- icons: a list of icons. This list is convert with qtDesigner into a resource (see the source.bat script)!					

English and Italian are currently supported; 
comments and program objects are written in a mixed English-Italian language; 
so I apologize for this ambiguity!!!

The main libraries used by this program are:
 - oracledb = connection to Oracle
 - pyqt6 = graphical user interface framework, where the layout creation was done using the
           Qt Designer graphical tool
 - qscintilla = the core of the text editor
 - qtlinguist = translation management, already native to the PyQt6 libraries but handled
                graphically through the Qt Linguist tool

Below is a list of the libraries that must be installed for the program to work.
								
Package                   Version
------------------------- ---------
altgraph                  0.17.5
art                       6.5
certifi                   2026.7.22
cffi                      2.1.1
charset-normalizer        3.5.1
cryptography              50.0.1
et_xmlfile                2.0.0
gitdb                     4.0.12
GitPython                 3.1.60
idna                      3.19
keyboard                  0.13.5
openpyxl                  3.1.5
oracledb                  3.4.1
packaging                 26.3
pefile                    2024.8.26
pillow                    12.3.0
pip                       26.2.1
pip-review                1.3.0
platformdirs              4.11.4
psutil                    7.2.2
pycparser                 3.0
PyGithub                  2.10.0
Pygments                  2.21.0
pyinstaller               6.22.2
pyinstaller-hooks-contrib 2026.7
PyJWT                     2.13.0
pymupdf                   1.28.2
PyNaCl                    1.6.2
PyQt6                     6.11.0
PyQt6-Charts              6.11.0
PyQt6-Charts-Qt6          6.11.2
PyQt6-QScintilla          2.14.1
PyQt6-Qt6                 6.11.2
PyQt6_sip                 13.12.0
pyscard                   2.3.1
pywin32-ctypes            0.2.3
requests                  2.34.2
setuptools                84.0.0
smmap                     5.0.3
sql-formatter             0.6.2
typing_extensions         4.16.0
urllib3                   2.7.0
xlrd                      2.0.2
xlsxwriter                3.2.9