# Text review pilot · ʿAmmār’s prayer report

This branch proposes three source checks for editorial review. No database rows were edited.
“Reviewed” in the code describes the checked text boundary only. It implies neither independent human sign-off nor a hadith grade.

| Witness | Page | Decision |
|---|---|---|
| alkafi-4204 | [al-Kāfī 3:104, no. 1](https://babelmadina.com/livre/kafi/572) | Move the question beginning في المرأة into the body. |
| tahdhib-1217 | [Tahdhīb 1:394, no. 45](https://thaqalayn.com/ar/hadith/41/1/19/45) | Use the same boundary. Preserve the wording and spacing of this edition. |
| collection:10565:2:521:224150 | [Jāmiʿ 2:521](https://lib.eshia.ir/10565/2/521) and [522](https://lib.eshia.ir/10565/2/522), no. 2941 | End the report at أتمت صلاتها. Separate the note beginning وقد استدل and the chapter beginning (18) باب. |

## Check before release

1. Read the page before and after each witness. Check who is speaking, where the chain ends and where the next report begins. Keep unresolved boundaries marked as disputed. Record the second reader and decision in the review history.
2. Run the tests and open the three UIDs on a copy of the live database. Compare raw and rendered readings character by character. Existing database review rows take precedence. Changed input needs a new check.
3. Search لا تنقض اليقين بالشك alone. The Jāmiʿ note should appear under commentary-only retrieval metadata and should give no primary witness credit. Search تدخل يدها as a positive control. A separate direct match elsewhere remains valid.
4. Compare the first two UIDs. The question must be present in both bodies, with no added حاضت. Keep the written spacing difference visible.
5. Check cached outputs and rebuild affected search indexes from the effective text before releasing. Verify both the search and the displayed report again.

## Extending the review

Freeze a manifest by edition, volume, page and UID. Work through each book in page order, including rejected fragments and page continuations. Track page coverage separately from report coverage so omitted reports are discoverable. Keep exact source, boundaries, rationale, editor, independent reviewer and unresolved alternatives. Prefer the existing HadithSplitReview store for bulk decisions. The three in-code records are regression examples. A corpus-scale edition needs a versioned data store with stale-review reporting.

Track source accuracy separately from narrator identity, route independence and school-specific grading. Never settle a disputed identification merely to finish a batch.
