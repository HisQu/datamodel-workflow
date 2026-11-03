# Apply to many documents

A **batch** applies one process schema to many documents. Each document becomes an ordinary Run,
run on your DMW Connector.

## Try it on one document first {#try}

Start a Run of the process schema on one document. When the result is right, start the batch from
that Run, so it runs exactly that process schema version.

## Start a batch {#start}

In the Run, choose **More → Apply to many documents**:

1. Choose the documents: the whole corpus, chosen keys, or a metadata value.
2. Press **Show what it runs on** and check the list.
3. Set how many run **At once**, what happens to **Steps that need a person**, and how results
   are grouped into change sets.
4. Press **Start the batch**.

## Follow a batch {#follow}

The batch page shows each document's state, the tokens used, and a link to its Run. If
your PC goes offline, the batch pauses and resumes later, without paying for any call twice.

Steps that need a person wait in each document's Run, under **Waiting for you**.
