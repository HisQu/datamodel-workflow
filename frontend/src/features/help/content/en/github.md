# Connect GitHub

A GitHub connection lets DMW read the private repositories you choose, so you can import them
into a project. It belongs to you alone, and it is not a way to sign in to DMW.

## What the connection is {#what}

- **It is yours.** One per person, made under **Connections** on your profile. Nobody else
  uses it or inherits it, not even your project.
- **It uses DMW's GitHub App,** the free way GitHub offers. The App may only read the
  contents of the repositories you install it on. It never writes to GitHub.
- **Your tokens stay on the server, encrypted.** DMW uses them only to fetch. They never
  appear in your browser, in a Thread, to an agent or on a connector.
- **Every fetch is checked again:** that you are still connected, may still manage curators
  in the project, and can still read the repository. If not, nothing new comes in.

## Connect {#connect}

1. Open your profile and, under **Connections**, press **Connect GitHub**.
2. GitHub asks you to authorize DMW's App. You come back to your profile, which says
   "Connected as" and your GitHub name.
3. Press **Install DMW's App on repositories** and choose only the repositories DMW should
   read. DMW sees nothing else.

If the row says "GitHub connection not configured", your installation has not set up the App
yet. Ask your administrator.

## Import a private repository {#private-repository}

1. In **Documents**, press **Import** and choose **Cloud**.
2. Enter the repository's `https://github.com/…` address. DMW checks it at once. For a
   private repository it says what is missing: connect GitHub, install the App on that
   repository, or connect again.
3. Confirm that everyone in the project may read what DMW copies, with its history. The copy
   follows the project's permissions, so this is your decision to share.
4. Press **Connect and run the import**. Each new commit is fetched through your connection
   and imported in a Thread, as for a public repository; see [Import documents](/help/import#cloud).

## Disconnect {#disconnect}

**Disconnect** under **Connections** stops the connection at once: sources you imported
through it are not fetched any more. What DMW has already copied stays in the project.

DMW also withdraws its access at GitHub. If GitHub does not confirm it, the profile says so;
then remove DMW's App yourself in your GitHub settings under **Applications**.

If GitHub stops accepting the connection, the row says so. Press **Connect GitHub again** to
keep fetching.

> [!NOTE/Coming later]
> Today a connection belongs to one person. Whether a project may hold a lasting grant of
> its own is still to be decided, and other providers will follow.
