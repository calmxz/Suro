---
status: accepted
---

# RapidOCR reads scans and photos, in a small service of its own

Suro reads the text of a scanned page and of a photo with RapidOCR, a free OCR engine, on its own server at Google Cloud. We chose this over Google's OCR because it did well in a test, has no fee for each page, and sends no page to another service. The owner decided points 1 to 6 on 2026-12-28, at the start of the work on [Read page photos and scans](https://github.com/calmxz/Suro/issues/71). That ticket has the measurements. Points 7 to 10 are the agent's part.

This replaces the trial of Google's OCR in ADR 0008, and it changes ADR 0013: a page goes to the OCR before Suro asks about it.

## The decision

1. **RapidOCR runs in a private service of its own,** in the folder `ocr/`, on Python 3.14. Two of its packages had no build for Python 3.15 on 2026-12-28, and Suro's server uses Python 3.15.
2. **`pypdf` still reads the pages with real text.** `pypdfium2` only turns a page into an image, which `pypdf` cannot do.
3. **At most 50 pages of a material go to the OCR.** A material with more unreadable pages is too long for Suro. A scan with a text of its own comes after the unreadable pages, and keeps that text when no place is left.
4. **The OCR reads each PDF page that code cannot read well:** a page with a picture and almost no text, a scan with a text of its own, and a page of broken characters. A page is a scan when pictures cover 60% of it and people see fewer than 150 letters on it, such as the stamp of a scanner app. A page with a picture and only hidden text is a scan too.
5. **If the OCR fails or is not sure of a page, the model reads the page alone.** Suro does not ask first. It tells the learner which pages it could not check against a text.
6. **If the OCR works and finds almost no text, Suro asks the learner.** Such a page can be a diagram, or a photo that nobody can read. The learner uses it as a picture, or leaves it out.
7. **"Not sure" is a confidence below 0.92.** In the test, each page that people read easily got 0.946 or more, and each page that was too blurry got 0.908 or less.
8. **A set of photos becomes one PDF on the server,** with one photo on each page. So the split, the tutor, and the page numbers need no second path. Suro's own copy is this PDF. The photos themselves give the fingerprint, because the bytes of the PDF change each time. The picture data of a JPEG goes into the PDF byte for byte, with no second compression. The server drops each other part of the file, because it can hold hidden data, such as the place. It makes a new JPEG only of a PNG, a WebP, a photo with four inks, a sideways photo, and a JPEG whose parts it does not understand.
9. **The judge gets each of these pages as an image,** and its prompt does not change. Only code reads the text of the OCR, to find the concept's own words.
10. **The table `ocr_lines` has the pages and the seconds of the OCR for each material.** They cost server time and no AI budget, so they are not in the ledger of the AI calls.

11. **No model guesses at a word or a number that it cannot read on a scan, a photo, or a picture.** The owner decided this on 2026-12-28. Code adds the rule to each instruction only when the material has such a page, so the instructions for other materials stay as they were tested.

## Considered options

- **Google's Document AI.** It costs $1.50 for 1,000 pages after the first 1,000 of a month, and takes 15 pages in a call. The owner keeps it as plan B if RapidOCR is not good enough. The class `Ocr` in `server/suro/outside/` is the only place that a change touches. A learner's pages then go to Google's OCR, so the consent text must name it first.
- **Google's Cloud Vision.** It has the same price, and takes 5 pages in a call.
- **Docling.** It can use RapidOCR too, and adds the layout and the tables of a page, which the model already reads from the real page. In the test, it needed 1.7 GB of memory, and the server has 1 GB.
- **RapidOCR in the server itself.** It has no build for Python 3.15, and it would take the only processor from the open sessions for minutes.
- **The tiny model of RapidOCR.** It is about three times as fast, but it found 82% of the numbers on the photos, and the small model 94%. Numbers and dates are what the check of the reading is for.
- **The model alone, with no OCR.** Then nobody checks the model's reading of a scan.

## Consequences

- The test used simulated photos of 7 English PDFs. Nobody has tested real phone photos, Filipino text, or Google's OCR on the same pages. [Test the reading on real materials](https://github.com/calmxz/Suro/issues/102) does.
- A page takes about 7 to 9 seconds on one core of a desktop computer, so 20 photos take 2 to 3 minutes before the reading check starts.
- Claude sees a page of a PDF with at most 1,568 visual tokens, about 930 by 1,320 pixels for a photo, and an image of its own with up to 4,784. The judge gets the images, and the split and the tutor get the PDF. On 12 simulated photos, RapidOCR found 95.9% of the words at the small size and 96.9% at the large one, so a normal page stays readable. Small print, or an open book with two pages in one photo, was not tested.
- PDF cannot hold a WebP or an AVIF, and Claude does not read AVIF, so the photos are JPEG.
- ONNX Runtime, which runs the models, sends events about its use to Microsoft by default. The service switches this off.
- After two failures in a row, or after 30 minutes, the other pages of the material do not wait for the OCR.
- Suro does not find a scan whose scanner put a visible text under the picture. It trusts that text.
- A slide with a full-page picture and fewer than 150 letters goes to the OCR too, although code can read it.
- A PDF that was unreadable before the OCR is read when the learner gives it again. This changes point 3 of ADR 0024 for a PDF.
- A confidence is high on a page where the OCR reads a few words and misses the rest. Such a page counts as read, and the check of the reading then finds the missing words.
- No code checks a quote word for word yet. When [Answer a question from the material with the page and the quote](https://github.com/calmxz/Suro/issues/73) builds that check, a miss on a scan means "not confirmed", and not "wrong".
- When the packages have a build for Python 3.15, the service can move to it. It stays a service of its own for the second reason above.
- The limits of the browser for a blurry, dark, or small photo are estimates from the same simulated photos.
- The test set of the judge has no image. It cannot show how well the judge reads a scan.
