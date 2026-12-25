"""English summaries of the earlier versions of the VAT Implementing Regulations.

Key: (article, group in which that text began). Each entry says how the text differed from the version after it.
"""
NO_SPECIAL = "the special registration scheme for real estate suppliers"

SUMMARY = {
    ("6", "2018-00"): "Paragraphs 1 to 4 only. The rule that leaves supplies of capital assets out of annual taxable supplies "
        "(paragraph 5) was added on 1 July 2020.",
    ("6", "2020-07"): "Paragraph 5 ended with a sentence that denied the capital asset exclusion to natural persons registered "
        f"under {NO_SPECIAL} in Article 9. That sentence was deleted with the scheme.",
    ("8", "2018-00"): "The original text of the Regulations. It had no paragraph 8, which requires the registration certificate to "
        "be displayed.",
    ("8", "2018-01"): "Paragraph 8 required the registration certificate to be displayed at the main place of business and its "
        "branches. It did not yet mention online stores.",
    ("9", "2018-00"): "Paragraph 7 treated anyone who made or intended to make a real estate supply as carrying on an economic "
        "activity, unless the property was used, or meant to be used, before the supply as the permanent home of that person "
        "or a closely related family member. There was no special registration scheme for real estate suppliers.",
    ("9", "2020-07"): "Paragraph 7 treated anyone who made or expected to make a real estate supply as carrying on an economic "
        "activity. If no input tax had been deducted on buying or building the property, it excepted: a home a "
        "natural person had not let or otherwise used for consideration in the previous twelve months, with "
        "conditions on its use as a home by that person or close relatives; transfers on inheritance; endowments, "
        "donations to charity or public-benefit bodies and documented wills; gifts to a spouse or relatives up to the"
        " second degree; transfers by a government body acting as a public authority; and cases set by the Board. "
        "Paragraph 8 set up a special registration scheme for real estate suppliers. Both paragraphs were deleted on "
        "4 October 2020, when real estate supplies became exempt.",
    ("9", "2020-10a"): "Paragraph 5 said that activities of a government body acting as a public authority were not an economic "
        "activity, without the three conditions of the present text. Paragraph 6 excluded employees' work for their employer. "
        "The rule on staff secondment (paragraph 7) did not exist.",
    ("10", "2018-00"): "Two or more legal persons could register as a tax group if each was resident and carried on an economic "
        "activity, 50% or more of the capital, votes or ownership was held by the same person or group, and at least "
        "one of them was a taxable person. Since 2025 every member must itself be entitled to register, the common "
        "owner must be the same legal person or persons, control by a legal person is an alternative test, and the "
        "conditions must be met for as long as the group is registered (paragraph 2). The bars on members in customs "
        "suspension zones, in another tax group or eligible for refunds also date from 2025.",
    ("11", "2018-00"): "One taxable person applied to form the group and became its representative, and the new tax identification "
        "number was issued to the representative on behalf of the group. The present text treats the group as a "
        "taxable person separate from its members, with its own number. The earlier text did not require an agreement"
        " appointing the representative and did not list the effects of group registration (now paragraph 7).",
    ("12", "2018-00"): "Paragraph 7 let the Authority remove tax group status for supplies between members, also with retroactive "
        "effect, only if the group led to tax advantages contrary to the purpose of the Law and obtaining them was a "
        "main purpose of forming the group. It did not mention cancelling the group's registration or removing a "
        "single member.",
    ("13", "2018-00"): "Paragraph 5 let the Authority cancel a registration only if the taxable person had not applied for "
        "deregistration. It did not cover persons who had not been entitled to register. Paragraph 8 barred every "
        "taxable person from applying in the first twelve months after registration, not only those registered "
        "voluntarily, and made no exception for a person that had stopped its economic activity.",
    ("13", "2020-07"): "Paragraph 5 also had item (c), on cancelling registrations made under " + NO_SPECIAL
        + ". It was deleted on 4 October 2020.",
    ("13", "2020-10a"): "Paragraph 1 did not mention the transfer of an activity and did not make approval depend on settling all "
        "tax obligations. Paragraph 13 (notice of a transfer) and paragraph 14 (keeping records after deregistration) did not exist.",
    ("14", "2018-00"): "Tax applied to all supplies of goods and services made by a taxable person in the Kingdom, or received by "
        "one under the reverse charge. On 1 July 2020 the text was limited to taxable supplies, and the words \"in the"
        " course of carrying on an economic activity\" were added for both.",
    ("14", "2020-07"): "One paragraph on the scope of tax. The list of transactions that count as supplies of services "
        "(paragraph 2) was added in 2025.",
    ("15", "2018-00"): "Paragraph 1 treated a deemed supply like a supply for consideration made in the course of an economic activity. "
        "There was no paragraph 9, under which no deemed supply arises if the input tax was not deducted.",
    ("15", "2020-07"): "Paragraph 1 treated a deemed supply like a supply for consideration made in the course of an economic "
        "activity; the present text covers the cases named in the Agreement, the Law and the Regulations. Under "
        "paragraph 7 a deemed supply arose when economic activity stopped, on the date of deregistration and at fair "
        "market value; the present text adds the case of a person no longer eligible for registration. Paragraphs 8 "
        "and 9 spoke only of tax deducted, not of tax refunded, and paragraph 9 did not require documents proving "
        "that no tax was deducted. ZATCA's list of changes leaves out the change to paragraph 1; we found it by "
        "comparing editions.",
    ("17", "2018-00"): "The transfer of an economic activity was not a supply if the goods and services transferred could operate as"
        " an activity by themselves, the recipient continued that activity at once, the recipient was or became a "
        "taxable person, and both parties agreed in writing. Under paragraph 2 the recipient took over the supplier's"
        " future rights and obligations in general terms. Added in 2025: the transfer must include all assets needed "
        "for the activity, the Authority must be notified of every transfer (before, only if it led to registration "
        "or deregistration), a transfer missing any condition is a taxable supply, the recipient does not answer for "
        "the supplier's earlier violations, and the supplier's tax number does not pass to the recipient.",
    ("20", "2018-00"): "The date of supply of real estate under the special registration scheme (then paragraph 6) was not yet regulated.",
    ("20", "2020-07"): "Paragraph 6 set the date of supply for real estate under the special registration scheme: the day the "
        "transfer of title was completed. It was deleted on 4 October 2020.",
    ("20", "2020-10a"): "For goods or services paid in instalments, paragraph 1 treated each instalment as a separate supply on its "
        "due date or the date of payment, whichever was earlier. The next text covers only services supplied in "
        "succession and paid in instalments on set dates. Paragraph 1 did not mention the invoice date or the rule "
        "that a supply arises at least once in every twelve months, and there was no rule for government procurement "
        "contracts (now paragraph 5).",
    ("20", "2021-11"): "Paragraph 6 dated a deemed supply on ceasing economic activity to the day of deregistration. The present "
        "text takes the earlier of the end of the activity and deregistration, and also covers a person no longer "
        "eligible for registration.",
    ("29", "2018-00"): "Paragraph 7 exempted life insurance and life reinsurance contracts. It did not yet say that the exemption "
        "also covers a service paid for by an explicit fee, commission or commercial discount.",
    ("30", "2018-00"): "Only the lease or licence of residential real estate was exempt. The article was called \"Leasing or licensing "
        "residential real estate\". Transfers of real estate became exempt on 4 October 2020.",
    ("32", "2018-00"): "Paragraph 7 applied the zero rate to goods in the Kingdom under customs duty suspension if the supplier kept "
        "evidence of where the goods were at the time of supply. Article 32 bis now covers this.",
    ("33", "2018-00"): "The zero rate for services to customers without a place of residence in a member state depended on six "
        "conditions (a to f), including evidence that the customer was resident outside the Council States, no "
        "benefit from the service to the customer or anyone else while in a member state, no work on goods or real "
        "estate there, and the supplier's intention that the service be used outside the Council States.",
    ("33", "2019-07"): "The zero rate was the rule and paragraph 2 listed the exceptions, as now. Item (a) did not yet say that separately "
        "supplied services connected to a special-case service are not caught by the exception.",
    ("33", "2022-12"): "Item (c) of paragraph 2 looked at whether the customer or any other person benefited from the service in a "
        "member state; the present text says a person connected with the customer. Item (d) covered services "
        "performed on goods in a member state; the present text says physically performed. There was no paragraph 3 "
        "on tourist refund operators.",
    ("34", "2018-00"): "Paragraph 2 applied the zero rate to international passenger transport only by qualifying means of transport, or by scheduled "
        "passenger services or cruises with a published timetable. Paragraph 8 required every such vehicle, ship or aircraft to be built for at least "
        "ten persons or for commercial goods and to serve mainly international transport.",
    ("34", "2022-12"): "Paragraph 4 applied the zero rate to qualifying means of transport, and to ships and aircraft built mainly for "
        "international transport, without a certificate from the customer. Paragraphs 9 and 10 (checks before issuing the "
        "certificate and the 75% test) did not exist.",
    ("36bis", "2022-12"): "Military goods qualified only if the supplier claiming the zero rate had manufactured them locally itself. "
        "The present text requires local manufacture but not by the same supplier.",
    ("38", "2018-00"): "Fair market value replaced the price paid for supplies between related parties if the price was lower and "
        "the customer could not fully deduct the input tax. The present text compares it with the agreed price, and "
        "also mentions persons dependent on the related parties and tax refunds.",
    ("39", "2018-00"): "Paragraph 1 valued a deemed supply at purchase price or cost and said that one arises only if input tax was "
        "deducted. It did not yet mention changed use of goods or capital assets.",
    ("39", "2020-07"): "Paragraph 1 valued a deemed supply at purchase price or cost, or at fair market value if these could not be "
        "established or the supply was of a used capital asset. Paragraph 2 valued goods held at deregistration at fair market value. The present "
        "paragraph 2, on payments by government bodies, replaced it.",
    ("40", "2018-00"): "Paragraph 2 spoke of adjusting the earlier tax return, not the tax already declared.",
    ("40", "2020-10a"): "To reduce its output tax for an unpaid supply, the taxable person had to hold a certificate from a licensed "
        "auditor that the debt had been written off. The next text requires the certificate to be submitted, from an "
        "auditor licensed in the Kingdom, and lets the Authority accept other evidence from a person with no duty to "
        "appoint an auditor.",
    ("40", "2023-06"): "Under paragraph 10 a customer that had not paid within twelve months of the supply date had to reduce its "
        "input tax. The present text counts from the month after the supply, names the return to use and excepts "
        "finance contracts such as finance leases and murabaha. Paragraph 3 spoke of output tax already declared, now"
        " output tax that had become due. Paragraph 11 did not name the return in which to adjust the tax after a "
        "later payment.",
    ("43", "2018-00"): "There was no paragraph 3, which makes tax on imported goods payable on importation and lets the Board postpone "
        "payment by up to thirty days in set cases.",
    ("44", "2018-00"): "There was no paragraph 8, which lets the Board allow import tax to be paid through the tax return in cases it "
        "sets, as an exception to paragraph 2.",
    ("46", "2018-00"): "There was no paragraph 12, which lets taxable government bodies apply for cash accounting as an exception to"
        " the limit in paragraph 1.",
    ("47", "2018-00"): "Paragraphs 2 and 3 covered only services supplied electronically by non-residents through an online "
        "interface or portal. Its operator was presumed to act in its own name on behalf of the supplier unless both "
        "conditions of paragraph 3 were met. The present text, from 2025, treats an electronic marketplace as buying "
        "and reselling the services, and also covers goods and services of unregistered resident suppliers and "
        "transfers of an activity.",
    ("49", "2018-00"): "There was no paragraph 9, which let suppliers deduct input tax on real estate meant for a taxable supply that "
        "then became exempt in October 2020.",
    ("50", "2018-00"): "The list of purchases without input tax deduction was shorter. Staff health care and insurance, and "
        "insurance of restricted vehicles, were not listed, and catering was limited to hotels, restaurants and "
        "similar places. A restricted vehicle was any road vehicle, unless it was used only for work, or was meant "
        "mainly for resale or for an activity that supplies the vehicle. The present text covers vehicles for up to "
        "ten persons and also excludes heavy equipment and emergency vehicles.",
    ("51", "2018-00"): "Paragraph 11 lists non-taxable and incidental uses for which input tax can still be deducted in proportion. "
        "The list did not yet include occasional exempt real estate supplies (now item c).",
    ("53", "2018-00"): "The original text of the Regulations. It had no paragraph 9, which requires an invoice with the simplified "
        "details in every case not covered by the other paragraphs.",
    ("53", "2018-01"): "There was no rule on invoices under the special registration scheme for real estate suppliers (then paragraph 10).",
    ("53", "2020-07"): "Paragraph 10 let a real estate supplier under the special registration scheme authorise the Authority or an "
        "approved body to issue the invoice. It was deleted on 4 October 2020.",
    ("53", "2020-10a"): "The text before e-invoicing. Paragraph 1 did not yet name sole establishments, exports, supplies between "
        "member states or zero-rated services to non-residents. A simplified invoice could be used for supplies below"
        " SAR 1,000. Paragraph 9 already required an invoice with the simplified details in every case not covered by"
        " the other paragraphs; the next text makes this an express duty to issue a simplified invoice to other "
        "customers. A summary invoice could cover a whole tax period, now one calendar month. Customers and third "
        "parties could issue invoices without the Authority's approval. Paragraphs 10 and 11 did not exist.",
    ("54", "2018-00"): "Credit and debit notes were tied to the difference between the tax shown on the invoice and the \"true value\""
        " of the supply; the next text says the tax due on the supply. They had to quote the serial number of the "
        "first invoice. There was no rule on correcting the supplier's or customer's details (now paragraph 3).",
    ("54", "2021-12"): "There was no deadline for issuing credit and debit notes (now paragraph 6: the fifteenth day of the "
        "following month).",
    ("58", "2018-00"): "The Authority had no power to set a different tax period for persons under the special registration scheme "
        "(then paragraph 8).",
    ("58", "2020-07"): "Paragraph 8 let the Authority set a different tax period for persons under the special registration scheme. "
        "It was deleted on 4 October 2020.",
    ("59", "2018-00"): "There was no rule on advance payment under the special registration scheme (then paragraph 9).",
    ("59", "2020-07"): "Paragraph 9 let persons under the special registration scheme pay in advance the tax due on a transfer of real "
        "estate. It was deleted on 4 October 2020.",
    ("60", "2018-00"): "Instalments could not run beyond twelve months. The text did not provide for an extension by the Board.",
    ("62", "2018-00"): "There were no special return procedures for persons under the special registration scheme (then paragraph 3).",
    ("62", "2020-07"): "Paragraph 3 set special return procedures for persons under the special registration scheme, including returns "
        "filled in beforehand by the Authority. It was deleted on 4 October 2020.",
    ("63", "2018-00"): "Paragraph 3 let a taxable person correct an error in the next return if the net tax difference was not less "
        "than SAR 5,000. The resolution published on 12 January 2018 changed this to less than SAR 5,000.",
    ("63", "2018-01"): "Paragraph 2 let a taxable person that had overstated the tax due correct the tax return at any time. The "
        "present text uses a later return. Under paragraph 3 net errors below SAR 5,000 could be corrected in the next return.",
    ("63", "2020-10a"): "Net errors below SAR 5,000 could be corrected in the next return (paragraph 3). The limit rose to SAR 15,000 "
        "in 2023.",
    ("63", "2023-06"): "The rules were the same in outline: 20 days to report tax understated, correction of overstated tax in a "
        "later return, SAR 15,000 for small errors. Small errors went into the next return; the present text says the"
        " return for the period in which the error was found. The five-year limit in paragraph 4 applied only to "
        "corrections linked to a refund claim, now to any correction of overstated tax.",
    ("64", "2018-00"): "There was no paragraph 10, which allows the Authority to examine and assess a return after the time limit if"
        " the taxable person agrees.",
    ("65", "2018-00"): "The Authority could ask for a cash or bank guarantee as a condition of registration if it had reason to "
        "suspect that the person would not pay. A cash guarantee was limited to the average quarterly output tax and "
        "could be kept for one more year. The next text allows a guarantee for tax obligations in general, doubles "
        "the base for non-residents without a tax representative, lets the Authority set limits and other methods of "
        "calculation, and allows repeated renewal.",
    ("66", "2018-00"): "Paragraph 3(b) required data entered in the computer system to be in Arabic. The next text says in Arabic "
        "where possible, without prejudice to other laws.",
    ("66", "2018-01"): "Any taxable person could appoint a third party to store its records. The next text limits this to residents "
        "and a third party established in the Kingdom, and requires non-residents without a tax representative to "
        "appoint such a third party.",
    ("66", "2019-07"): "Under paragraph 3 a computer system or server holding the records had to be physically in the Kingdom, but a"
        " person with an establishment there could keep its central system abroad if its branch had a terminal. "
        "Original documents had to be kept in the Kingdom. There was no reference to e-invoicing.",
    ("68", "2018-00"): "Objections went to the competent judicial authority under Royal Decree M/113, the Income Tax Law and the Law. "
        "The present text refers to the working rules of the tax committees (Royal Order 25711).",
    ("69", "2018-00"): "Paragraph 5 allowed set-off of a credit balance in the tax account against sums due to the Authority. The "
        "present text speaks of refundable amounts and of sums due under any other law the Authority administers. "
        "There was no paragraph 7, which lets the Authority examine a period within a year of a refund claim.",
    ("70", "2018-00"): "Paragraph 8 refused refunds of tax on the purchases listed in Article 50, without the exception for eligible "
        "persons under paragraph 2. Paragraph 11 gave a fixed 20 days to supply information.",
    ("70", "2019-07"): "There was no paragraph 14, which lets licensed real estate developers register for refunds.",
    ("70", "2020-10a"): "Under paragraph 1 the Authority, not the Minister of Finance, could let designated persons claim refunds, "
        "and the Minister of Finance issued the list of those persons. The Board already issued the list under "
        "paragraph 2. In the next text the Board or its delegate issues both lists.",
    ("70", "2023-06"): "Paragraphs 1 to 14 had a different layout. A claim could be made for a quarter or a calendar year within six"
        " months of the end of the calendar year, for at least SAR 1,000, and was paid within 60 days. The article "
        "was rewritten in 2025: claims can be monthly in some cases, the six months run from the end of the refund "
        "period, a claim cannot be changed once filed, the minimum is SAR 5,000, and payment is due within 30 working"
        " days of the notice of approval.",
    ("73", "2018-00"): "Tourist refunds went through one or more authorised operators, which collected the evidence, received the "
        "refund from the Authority and paid the tourist, less a commission. Paragraph 7 said that the Authority had "
        "no duty to refund individual tourists. The article was rewritten in 2025: it defines tourist and eligible "
        "goods, requires purchase from an approved supplier and makes the operator jointly liable for wrong refunds.",
    ("74", "2018-00"): "Paragraph 1 already required tax returns and payments on the due date, working day or not. Paragraph 2 moved"
        " other acts due on a non-working day to the next working day, but did not say expressly that paragraph 1 "
        "comes first. Those words were added on 4 October 2020.",
    ("75", "2018-00"): "Paragraph 5 said that an interpretive opinion or decision binds neither the Authority nor any taxable person. "
        "It was deleted in 2023.",
    ("77", "2018-00"): "A non-resident taxable person had to appoint a tax representative, who was jointly liable for its tax. Since "
        "2019 the appointment is optional, the representative's yearly liability is capped, and non-residents must give a guarantee.",
    ("78", "2018-00"): "Paragraph 3 required a paper copy of notices under Articles 65 and 66 to be sent to the taxable person's "
        "address. The present text requires an electronic copy.",
    ("79", "2018-00"): "Paragraph 6 treated a member state that had not started to apply VAT as outside the Council territory; the "
        "next text adds states without an electronic services system shared with the Kingdom. Paragraph 7 covered "
        "goods moving between member states until all of them used the electronic services system.",
    ("79", "2019-07"): "There was no paragraph 10, which sets the transitional rules for the increase of the rate from 5% to 15% "
        "on 1 July 2020.",
}
