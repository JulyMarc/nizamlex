"""English summaries of the earlier versions of the VAT Implementing Regulations.

Key: (article, group in which that text began). Each entry says how the text differed from the version after it.
"""
NO_SPECIAL = "the special registration scheme for real estate suppliers"

SUMMARY = {
    ("6", "2018-00"): "Paragraphs 1 to 4 only. The rule that leaves supplies of capital assets out of annual taxable supplies "
        "(paragraph 5) was added on 1 July 2020.",
    ("6", "2020-07"): "Paragraph 5 ended with a sentence that denied the capital asset exclusion to natural persons registered "
        f"under {NO_SPECIAL} in Article 9. That sentence was deleted with the scheme.",
    ("8", "2018-00"): "Paragraph 8 required the registration certificate to be displayed at the main place of business and its "
        "branches. It did not yet mention online stores.",
    ("9", "2018-00"): "Paragraph 7 treated anyone who made or intended to make a real estate supply as carrying on an economic "
        "activity, unless the property was used, or meant to be used, before the supply as the permanent home of that person "
        "or a closely related family member. There was no special registration scheme for real estate suppliers.",
    ("9", "2020-07"): "Paragraph 7 treated anyone who made or expected to make a real estate supply as carrying on an economic "
        "activity, with listed exceptions: a home used by the owner or close relatives for at least 183 days in the previous "
        "twelve months, transfers on inheritance, endowments and donations to charity, gifts to a spouse or relatives up to the second degree, transfers "
        "by a government body acting as a public authority, and cases set by the Board. Paragraph 8 set up a special registration scheme "
        "for real estate suppliers. Both paragraphs were deleted on 4 October 2020, when real estate supplies became exempt.",
    ("9", "2020-10a"): "Paragraph 5 said that activities of a government body acting as a public authority were not an economic "
        "activity, without the three conditions of the present text. Paragraph 6 excluded employees' work for their employer. "
        "The rule on staff secondment (paragraph 7) did not exist.",
    ("10", "2018-00"): "Two or more legal persons could register as a tax group if each was resident and carried on an economic "
        "activity, 50% or more of the capital, votes or ownership was held by the same person or group, and at least one of them was a taxable "
        "person. The bars on members in customs suspension zones, in another tax group or eligible for refunds were added in 2025.",
    ("11", "2018-00"): "One taxable person applied to form the group and became its representative. The text did not require an "
        "agreement appointing the representative and did not list the effects of group registration (now paragraph 7).",
    ("12", "2018-00"): "Paragraph 7 let the Authority end a tax group, also with retroactive effect, only if the group led to tax "
        "advantages contrary to the purpose of the Law and obtaining them was a main purpose of forming the group. It did not "
        "provide for removing a single member.",
    ("13", "2018-00"): "Paragraph 5 let the Authority cancel a registration if the taxable person did not apply for it. Paragraph 8 "
        "barred every taxable person from applying in the first twelve months after registration, not only those registered voluntarily.",
    ("13", "2020-07"): "Paragraph 5 also had item (c), on cancelling registrations made under " + NO_SPECIAL
        + ". It was deleted on 4 October 2020.",
    ("13", "2020-10a"): "Paragraph 1 did not mention the transfer of an activity and did not make approval depend on settling all "
        "tax obligations. Paragraph 13 (notice of a transfer) and paragraph 14 (keeping records after deregistration) did not exist.",
    ("14", "2018-00"): "Tax applied to all supplies of goods and services made by a taxable person in the Kingdom. The words "
        "\"in the course of carrying on an economic activity\" were added on 1 July 2020.",
    ("14", "2020-07"): "One paragraph on the scope of tax. The list of transactions that count as supplies of services "
        "(paragraph 2) was added in 2025.",
    ("15", "2018-00"): "Paragraph 1 treated a deemed supply like a supply for consideration made in the course of an economic activity. "
        "There was no paragraph 9, under which no deemed supply arises if the input tax was not deducted.",
    ("15", "2020-07"): "Paragraph 1 treated a deemed supply like a supply for consideration made in the course of an economic activity; "
        "the present text covers the cases named in the Agreement, the Law and the Regulations. Under paragraph 7 a deemed supply arose when "
        "economic activity stopped, on the date of deregistration and at fair market value. ZATCA's list of changes leaves out the change to "
        "paragraph 1; we found it by comparing editions.",
    ("17", "2018-00"): "The transfer of an economic activity was not a supply if the goods and services transferred could operate as an "
        "activity by themselves, the recipient continued that activity at once, and the recipient was or became a taxable person. The "
        "duty to notify the Authority, and the rule that a transfer missing any condition is a taxable supply, were added in 2025.",
    ("20", "2018-00"): "The date of supply of real estate under the special registration scheme (then paragraph 6) was not yet regulated.",
    ("20", "2020-07"): "Paragraph 6 set the date of supply for real estate under the special registration scheme: the day the "
        "transfer of title was completed. It was deleted on 4 October 2020.",
    ("20", "2020-10a"): "For supplies paid in instalments, paragraph 1 treated each instalment as a separate supply on its due date "
        "or the date of payment, whichever was earlier. The invoice date and the twelve-month minimum were not mentioned, and there "
        "was no rule for government procurement contracts (now paragraph 5).",
    ("20", "2021-11"): "Paragraph 6 dated a deemed supply on ceasing economic activity to the day of deregistration. The present text "
        "takes the earlier of the end of the activity and deregistration.",
    ("29", "2018-00"): "Paragraph 7 exempted life insurance and reinsurance. It did not yet say that the exemption also covers a "
        "service paid for by an explicit fee, commission or commercial discount.",
    ("30", "2018-00"): "Only the lease or licence of residential real estate was exempt. The article was called \"Leasing or licensing "
        "residential real estate\". Transfers of real estate became exempt on 4 October 2020.",
    ("32", "2018-00"): "Paragraph 7 applied the zero rate to goods in the Kingdom under customs duty suspension if the supplier kept "
        "evidence of where the goods were at the time of supply. Article 32 bis now covers this.",
    ("33", "2018-00"): "The zero rate for services to customers without a place of residence in a member state depended on six "
        "conditions (a to f), including no benefit from the service inside a member state, no work on goods or real estate there, and no evidence that "
        "the service would be used in the Council States.",
    ("33", "2019-07"): "The zero rate was the rule and paragraph 2 listed the exceptions, as now. Item (a) did not yet say that separately "
        "supplied services connected to a special-case service are not caught by the exception.",
    ("33", "2022-12"): "Item (c) of paragraph 2 looked at whether the customer or any other person benefited from the service in a "
        "member state; the present text says a person connected with the customer. There was no paragraph 3 on tourist refund operators.",
    ("34", "2018-00"): "Paragraph 2 applied the zero rate to international passenger transport only by qualifying means of transport, or by scheduled "
        "passenger services or cruises with a published timetable. Paragraph 8 required every vehicle, ship or aircraft to carry at least "
        "ten persons or goods commercially and to serve mainly international transport.",
    ("34", "2022-12"): "Paragraph 4 applied the zero rate to qualifying means of transport, and to ships and aircraft built mainly for "
        "international transport, without a certificate from the customer. Paragraphs 9 and 10 (checks before issuing the "
        "certificate and the 75% test) did not exist.",
    ("36bis", "2022-12"): "Military goods qualified only if the supplier claiming the zero rate had manufactured them locally itself. "
        "The present text requires local manufacture but not by the same supplier.",
    ("38", "2018-00"): "Fair market value replaced the price for supplies between related parties if the price was lower and the "
        "customer could not fully deduct the input tax. The conditions were worded more briefly and did not mention refunds.",
    ("39", "2018-00"): "Paragraph 1 valued a deemed supply at purchase price or cost and said that one arises only if input tax was "
        "deducted. It did not yet mention changed use of goods or capital assets.",
    ("39", "2020-07"): "Paragraph 1 valued a deemed supply at purchase price or cost, or at fair market value if these could not be "
        "established or the supply was of a used capital asset. Paragraph 2 valued goods held at deregistration at fair market value. The present "
        "paragraph 2, on payments by government bodies, replaced it.",
    ("40", "2018-00"): "Paragraph 2 spoke of adjusting the earlier tax return, not the tax already declared.",
    ("40", "2020-10a"): "To write off a bad debt the taxable person had to hold a certificate from its licensed auditor. Taxpayers "
        "without a duty to appoint an auditor could not yet offer other evidence.",
    ("40", "2023-06"): "Under paragraph 10 a customer that had not paid within twelve months of the supply date had to reduce its input "
        "tax. The present text counts from the month after the supply, names the return to use and excepts finance contracts "
        "such as finance leases and murabaha.",
    ("43", "2018-00"): "There was no paragraph 3, which makes tax on imported goods payable on importation and lets the Board postpone "
        "payment by up to thirty days in set cases.",
    ("44", "2018-00"): "There was no paragraph 8, which lets the Board allow import tax to be paid through the tax return in cases it "
        "sets, as an exception to paragraph 2.",
    ("46", "2018-00"): "There was no paragraph 12, which lets taxable government bodies apply for cash accounting.",
    ("47", "2018-00"): "Paragraphs 2 and 3 covered only electronic services supplied by non-residents through an online interface or "
        "portal. Its operator was presumed to act in its own name on behalf of the supplier unless both conditions of paragraph 3 were "
        "met. The rules on electronic marketplaces, unregistered resident suppliers and transfers of an activity date from 2025.",
    ("49", "2018-00"): "There was no paragraph 9, which let suppliers deduct input tax on real estate meant for a taxable supply that "
        "then became exempt in October 2020.",
    ("50", "2018-00"): "The list of purchases without input tax deduction was shorter. Staff health insurance was not listed, catering "
        "was limited to hotels, restaurants and similar places, and a restricted vehicle was any road vehicle not used only for "
        "work or for resale.",
    ("51", "2018-00"): "The list of incidental supplies left out of proportional deduction did not include occasional exempt "
        "real estate supplies (now item c).",
    ("53", "2018-00"): "There was no rule on invoices under the special registration scheme for real estate suppliers (then paragraph 10).",
    ("53", "2020-07"): "Paragraph 10 let a real estate supplier under the special registration scheme authorise the Authority or an "
        "approved body to issue the invoice. It was deleted on 4 October 2020.",
    ("53", "2020-10a"): "The text before e-invoicing. An invoice was due for supplies to taxable and legal persons. A simplified invoice "
        "was allowed for supplies below SAR 1,000. Customers and third parties could issue invoices without the Authority's "
        "approval. Paragraphs 10 and 11 did not exist, and paragraph 9 covered cases not mentioned elsewhere in the article.",
    ("54", "2018-00"): "Credit and debit notes were tied to the difference between the invoiced amount and the \"true value\" of the "
        "supply, and had to quote the serial number of the first invoice. There was no rule on correcting the supplier's or "
        "customer's details (now paragraph 3).",
    ("54", "2021-12"): "There was no deadline for issuing credit and debit notes (now paragraph 6: the fifteenth day of the "
        "following month).",
    ("58", "2018-00"): "There was no separate tax period for persons under the special registration scheme (then paragraph 8).",
    ("58", "2020-07"): "Paragraph 8 let the Authority set a different tax period for persons under the special registration scheme. "
        "It was deleted on 4 October 2020.",
    ("59", "2018-00"): "There was no rule on advance payment under the special registration scheme (then paragraph 9).",
    ("59", "2020-07"): "Paragraph 9 let persons under the special registration scheme pay in advance the tax due on a transfer of real "
        "estate. It was deleted on 4 October 2020.",
    ("60", "2018-00"): "Instalments could not run beyond twelve months. The text did not provide for an extension by the Board.",
    ("62", "2018-00"): "There were no special return procedures for persons under the special registration scheme (then paragraph 3).",
    ("62", "2020-07"): "Paragraph 3 set special return procedures for persons under the special registration scheme, including returns "
        "filled in beforehand by the Authority. It was deleted on 4 October 2020.",
    ("63", "2018-00"): "Paragraph 2 let a taxable person that had overstated the tax due correct the tax return at any time. The "
        "present text uses a later return. Under paragraph 3 net errors below SAR 5,000 could be corrected in the next return.",
    ("63", "2020-10a"): "Net errors below SAR 5,000 could be corrected in the next return (paragraph 3). The limit rose to SAR 15,000 "
        "in 2023.",
    ("63", "2023-06"): "The rules were the same in outline: 20 days to report tax understated, correction of overstated tax in a "
        "later return, SAR 15,000 for correction in the next return. The present text names the return in which each correction goes.",
    ("64", "2018-00"): "There was no paragraph 10, which allows an examination after the time limit if the taxable person agrees.",
    ("65", "2018-00"): "The Authority could ask for a cash or bank guarantee as a condition of registration if it had reason to "
        "suspect that the person would not pay. The guarantee was limited to the average quarterly output tax. The present text allows "
        "a guarantee for tax obligations in general and doubles the base for non-residents without a tax representative.",
    ("66", "2018-00"): "Any taxable person could appoint a third party to store its records. The present rules limit this to residents and "
        "a third party established in the Kingdom, and require non-residents without a tax representative to appoint one.",
    ("66", "2019-07"): "Under paragraph 3 a computer system or server holding the records had to be physically in the Kingdom, or "
        "accessible through a terminal at a branch there. There was no reference to e-invoicing.",
    ("68", "2018-00"): "Objections went to the competent judicial authority under Royal Decree M/113, the Income Tax Law and the Law. "
        "The present text refers to the working rules of the tax committees (Royal Order 25711).",
    ("69", "2018-00"): "Paragraph 5 allowed set-off of a credit balance in the tax account. There was no paragraph 7, which lets "
        "the Authority examine a period within a year of a refund claim.",
    ("70", "2018-00"): "Paragraph 8 refused refunds of tax on the purchases listed in Article 50, without the exception for eligible "
        "persons under paragraph 2. Paragraph 11 gave a fixed 20 days to supply information.",
    ("70", "2019-07"): "There was no paragraph 14, which lets licensed real estate developers register for refunds.",
    ("70", "2020-10a"): "Under paragraph 1 the Authority, not the Minister of Finance, could let designated persons claim refunds. "
        "The Minister of Finance issued the list of eligible persons.",
    ("70", "2023-06"): "Paragraphs 1 to 14 had a different layout. A claim could be made for a quarter or a calendar year within six "
        "months of the end of the year, for at least SAR 1,000, and was paid within 60 days. The article was rewritten in 2025; the "
        "minimum is now SAR 5,000 and payment is due within 30 working days of the notice of approval.",
    ("73", "2018-00"): "Tourist refunds went through one or more authorised operators, which collected the evidence and paid the "
        "tourist, less a commission. The article was rewritten in 2025 with definitions of tourist and eligible goods.",
    ("74", "2018-00"): "Paragraph 2 moved acts due on a non-working day to the next working day. The reservation for tax returns and "
        "payments (paragraph 1) was added on 4 October 2020.",
    ("75", "2018-00"): "Paragraph 5 said that an interpretive opinion or decision binds neither the Authority nor any taxable person. "
        "It was deleted in 2023.",
    ("77", "2018-00"): "A non-resident taxable person had to appoint a tax representative, who was jointly liable for its tax. Since "
        "2019 the appointment is optional, the representative's yearly liability is capped, and non-residents must give a guarantee.",
    ("78", "2018-00"): "Paragraph 3 required a paper copy of notices to be sent to the taxable person's address.",
    ("79", "2018-00"): "Paragraph 6 treated a member state that had not started to apply VAT as outside the Council territory. "
        "Paragraph 7 covered goods moving between member states until all of them used the electronic services system.",
    ("79", "2019-07"): "There was no paragraph 10, which sets the transitional rules for the increase of the rate from 5% to 15% "
        "on 1 July 2020.",
}
