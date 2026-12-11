using System.ComponentModel;
using System.Runtime.InteropServices;

namespace SigmaBrowser;

internal static class CredentialVault
{
    private const string LegacyCredentialPrefix = "IdleDock/Account/";
    private const uint Generic = 1;
    private const uint LocalMachine = 2;
    private const int NotFound = 1168;

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct Credential
    {
        public uint Flags;
        public uint Type;
        public string? TargetName;
        public string? Comment;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastWritten;
        public uint BlobSize;
        public IntPtr Blob;
        public uint Persist;
        public uint AttributeCount;
        public IntPtr Attributes;
        public string? TargetAlias;
        public string? UserName;
    }

    [DllImport("advapi32.dll", EntryPoint = "CredReadW", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    private static extern bool Read(string target, uint type, uint flags, out IntPtr credential);

    [DllImport("advapi32.dll", EntryPoint = "CredWriteW", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    private static extern bool Write(ref Credential credential, uint flags);

    [DllImport("advapi32.dll", EntryPoint = "CredDeleteW", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    private static extern bool Delete(string target, uint type, uint flags);

    [DllImport("advapi32.dll", EntryPoint = "CredFree", ExactSpelling = true)]
    private static extern void Free(IntPtr credential);

    private static string Target(string profile) => LegacyCredentialPrefix + profile;

    public static (string Username, string Password)? Lookup(string profile)
    {
        if (!Read(Target(profile), Generic, 0, out var pointer))
        {
            var error = Marshal.GetLastWin32Error();
            if (error == NotFound) return null;
            throw new Win32Exception(error);
        }
        try
        {
            var item = Marshal.PtrToStructure<Credential>(pointer);
            var password = Marshal.PtrToStringUni(item.Blob, (int)item.BlobSize / sizeof(char));
            return (item.UserName ?? "", password ?? "");
        }
        finally { Free(pointer); }
    }

    public static void Save(string profile, string username, string password)
    {
        var blob = Marshal.StringToHGlobalUni(password);
        try
        {
            var item = new Credential
            {
                Type = Generic, TargetName = Target(profile), UserName = username,
                Blob = blob, BlobSize = (uint)(password.Length * sizeof(char)), Persist = LocalMachine,
            };
            if (!Write(ref item, 0)) throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        finally { Marshal.ZeroFreeGlobalAllocUnicode(blob); }
    }

    public static void Remove(string profile)
    {
        if (Delete(Target(profile), Generic, 0)) return;
        var error = Marshal.GetLastWin32Error();
        if (error != NotFound) throw new Win32Exception(error);
    }
}
