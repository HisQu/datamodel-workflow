# Import documents

Open a new tab with **+** in the menu bar > **Documents** > **Import** on the left, above the
document list.

This opens a new import Run:

1. Choose **Local** or **Cloud**, add a document or a folder, and choose the corpus to add
   it to.
2. Choose **Upload and run the import** or **Connect and run the import** to start the
   import Run.
3. Tool step: DMW tries to convert the documents.
4. Look through what the converter produced.

Once the Run has finished, a curator of the corpus can approve merging the documents into
the corpus.

How documents are cut into segments follows the project's **Segmentation rules**, which the
process schema reads. Adapt them to your documents through a change set.

If **Start** is grey, the reason stands beside it: choose files, give an address, name the
corpus, or the project has no import process schema yet. Right after the server starts, it
may still be installing the DMW library, which brings "Ingest text documents": the form says
so and goes on by itself once it is installed.

> [!NOTE/Changing the import]
> **Open the tool** shows how the tool works. Change it like any other item: the change is
> reviewed in a Run before it counts.

## From your PC {#local}

Drop a file or a folder on the drop zone, or click it to choose files or a folder. Then
choose the corpus, or name a new one.

- **A JSON Lines file** (`.jsonl`) is imported as it is, by an import Run. Each line is one
  document: `{"key": "…", "text": "…", "metadata": {…}}`. Keys must be unique.
- Other documents or folders are adapted to DMW by an import Run.

Either way, a curator of the corpus reviews the result before it counts. A corpus takes one
kind: once its first upload was documents, it takes no JSON Lines file, and the other way
round.

## From a Git repository {#cloud}

Give the repository's `https://` address, the corpus, and whether new commits are imported
**automatically** or **on request**. Under **Advanced** are the branch (`main`) and how often
DMW looks for new commits.

DMW keeps its own copy of the repository and only reads from the original. Each new commit
runs the import process schema in a Run and is reviewed, as with an upload. The connected
sources are listed on the Documents page, with **Update now**.

### Which documents {#folder}

- **Formats:** TXT, Markdown, HTML, DOCX and PDF. Other files are skipped and listed in the
  findings you check in the Run.
- **Subfolders** are fine. Files are read in path order.
- **One document per file**, unless something else applies. The project's Segmentation
  rules can split a file into several documents instead, at headings, pages or a pattern.
- **Headings make sections.** A document is cut at Markdown headings (`#`, `##`, `###`),
  then into paragraphs. HTML and DOCX headings count as Markdown headings; a file without
  headings goes straight to paragraphs.
- **The path is the document's key**, such as `letters/1520-03.txt`. The folder's own name
  is not part of it. Upload the same folder again and changed files become new versions; a
  renamed file becomes a new document.
- **Names** may contain spaces and umlauts, but not `\`, `:` or control characters.
- If files that are already in the corpus are uploaded again, the files in the corpus are
  replaced by the newly uploaded version once a curator approves.

> [!NOTE/Private repositories]
> DMW reads a private GitHub repository through your own GitHub connection: see
> [Connect GitHub](/help/github#private-repository). DMW can't fetch other hosts' private
> repositories yet; import their files from your PC.
