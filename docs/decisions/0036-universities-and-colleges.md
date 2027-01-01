# 0036. Universities are private and third sector; colleges are local government and schools

Date: 01/01/2027. Status: accepted. Amends [ADR 0029](0029-recipient-sector.md) (K19's name rules and review seed) and [ADR 0031](0031-what-gets-bought-in-march.md) (one more reviewed expense type).

## Context
K19 had no rule for universities, and its college rule only caught names ending in "College". The same kind of body landed in different sectors:
- **Universities were in four sectors.** "UNIVERSITY OF LEEDS" was private because "University" counts as an organisation word. "LEEDS UNIVERSITY OF" was central government, because DHSC's supplier type is `govn`. So were King's College London and Imperial.
- **Colleges were in three.** £6.9bn was unclassified ("NEW COLLEGE DURHAM") and about £1bn private, because "College of Technology" has a company word in it.
- **One student loans name was private.** "Student Loans Co Ltd Invest to Save" is the Student Loans Company, which is central government.

The ONS guide answers most of it. It lists "UK universities (en-bloc)" as non-profit institutions serving households, outside the public sector, and English further education and sixth form colleges as central government. ADR 0029 already puts colleges with schools.

## Options
1. **Follow the ONS guide for both**, with name rules (chosen).
2. **Put universities in the public sector.** They get a lot of public money, but that isn't how the ONS decides, and K19 follows the ONS.
3. **Leave them to DHSC's supplier type.** It's one department's label, and it splits the same university in two.

## Decision
- **Universities** are private and third sector, including King's, Imperial, the LSE and the London School of Hygiene and Tropical Medicine, whose names don't say "University".
- **Academies, free schools and technical colleges a university sponsors** are local government and schools. **University hospitals** are NHS.
- **Colleges** are local government and schools wherever "College" comes in the name. Two kinds aren't: royal colleges, which are professional bodies, and a college whose every spelling has a company's legal form. Further education corporations are statutory bodies, so "Ltd" every time means a private training firm.
- **The review seed** has the exceptions: the Student Loans name, and Askham Bryan College and Morley College, which are public but always appear as "Ltd".

## Consequences
- £4.8bn of university payments move from central government to private and third sector, and £6.9bn of college payments from unclassified to local government and schools.
- **The March finding changes** ([ADR 0031](0031-what-gets-bought-in-march.md)). Research and development now has the highest March index (2.67). DHSC pays universities for research all year, but March is 1.85 to 4.50 times the average month in all ten years. The `govn` label was hiding it.
- K25 goes from 0.976 to 0.979, and DfE's from 0.955 to 0.961.
- Cabinet Office fell to 94.9% on the expense type coverage test, so I reviewed one more type.
- Some are still wrong, all of them small. A private college with a spelling that has no "Ltd" counts as a school (I found one). Welsh colleges have been outside the public sector since 2015 and count as schools too (£0.6m).
