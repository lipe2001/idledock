using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Text.Json;

namespace SigmaBrowser;

internal static class DeckStyle
{
    public static Color Background { get; private set; } = ColorTranslator.FromHtml("#111820");
    public static Color Sidebar { get; private set; } = ColorTranslator.FromHtml("#151f29");
    public static Color Surface { get; private set; } = ColorTranslator.FromHtml("#1c2935");
    public static Color Border { get; private set; } = ColorTranslator.FromHtml("#2e414e");
    public static Color Selected { get; private set; } = ColorTranslator.FromHtml("#2b414d");
    public static Color Foreground { get; private set; } = ColorTranslator.FromHtml("#dce4eb");
    public static Color Muted { get; private set; } = ColorTranslator.FromHtml("#a9bbc7");

    public static void ApplyPalette(LayoutPalette palette, params Control?[] roots)
    {
        var colors = new Dictionary<Color, Color>();
        Background = Map(Background, palette.Background);
        Sidebar = Map(Sidebar, palette.Sidebar);
        Surface = Map(Surface, palette.Surface);
        Border = Map(Border, palette.Border);
        Selected = Map(Selected, palette.Selected);
        Foreground = Map(Foreground, palette.Foreground);
        Muted = Map(Muted, palette.Muted);
        foreach (var root in roots)
            if (root is not null) Apply(root);

        Color Map(Color previous, string value) => colors[previous] = ColorTranslator.FromHtml(value);
        void Apply(Control control)
        {
            if (colors.TryGetValue(control.BackColor, out var surface)) control.BackColor = surface;
            if (colors.TryGetValue(control.ForeColor, out var text)) control.ForeColor = text;
            if (control is Button button) button.FlatAppearance.BorderColor = Border;
            foreach (Control child in control.Controls) Apply(child);
        }
    }

    public static readonly Font TextFont = new("Segoe UI", 9);
    public static readonly Font SmallFont = new("Segoe UI", 8);
    public static readonly Font BoldFont = new("Segoe UI", 9, FontStyle.Bold);

    public static readonly Image RefreshIcon = DrawIcon((g, p) =>
    {
        g.DrawArc(p, 3, 3, 12, 12, -50, 292);
        g.DrawLines(p, [new Point(14, 2), new Point(14, 6), new Point(10, 6)]);
    });
    public static readonly Image SoundIcon = Speaker(false);
    public static readonly Image MuteIcon = Speaker(true);
    public static readonly Image FocusIcon = DrawIcon((g, p) =>
    {
        g.DrawLines(p, [new Point(10, 3), new Point(15, 3), new Point(15, 8)]);
        g.DrawLine(p, 15, 3, 10, 8);
        g.DrawLines(p, [new Point(3, 10), new Point(3, 15), new Point(8, 15)]);
        g.DrawLine(p, 3, 15, 8, 10);
    });
    public static readonly Image RestoreIcon = DrawIcon((g, p) =>
    {
        g.DrawLines(p, [new Point(4, 8), new Point(8, 8), new Point(8, 4)]);
        g.DrawLine(p, 8, 8, 3, 3);
        g.DrawLines(p, [new Point(14, 10), new Point(10, 10), new Point(10, 14)]);
        g.DrawLine(p, 10, 10, 15, 15);
    });

    private static Image Speaker(bool muted) => DrawIcon((g, p) =>
    {
        g.DrawPolygon(p, [new Point(2, 7), new Point(5, 7), new Point(8, 4), new Point(8, 14), new Point(5, 11), new Point(2, 11)]);
        if (muted)
        {
            g.DrawLine(p, 11, 7, 16, 12);
            g.DrawLine(p, 16, 7, 11, 12);
        }
        else
        {
            g.DrawArc(p, 8, 6, 5, 6, -63, 126);
            g.DrawArc(p, 8, 3, 9, 12, -63, 126);
        }
    });

    private static Bitmap DrawIcon(Action<Graphics, Pen> draw)
    {
        var image = new Bitmap(18, 18, PixelFormat.Format32bppPArgb);
        using var graphics = Graphics.FromImage(image);
        graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var pen = new Pen(ColorTranslator.FromHtml("#7796a5"), 1.35f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round };
        draw(graphics, pen);
        return image;
    }

    public static Button Button(string text, Action action, int width = 190, int height = 32)
    {
        var button = new Button
        {
            Text = text, Width = width, Height = height, BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand, UseVisualStyleBackColor = false,
            Margin = new Padding(0, 0, 0, 6), AutoEllipsis = true,
        };
        button.FlatAppearance.BorderColor = Border;
        button.Click += (_, _) => action();
        return button;
    }

    public static Label Label(string text, bool bold = false, bool small = false) => new()
    {
        Text = text, Font = bold ? BoldFont : small ? SmallFont : TextFont,
        ForeColor = small ? Muted : Foreground, AutoEllipsis = true,
        TextAlign = ContentAlignment.MiddleLeft,
    };
}

internal sealed record Theme(string Id, string Name, string Region, string Accent, string Surface)
{
    public override string ToString() => Name;
}

internal sealed class ThemeArt : IDisposable
{
    private readonly string root = Path.Combine(AppContext.BaseDirectory, "assets", "mascots");
    private readonly Dictionary<(string, int), Image> stills = new();
    private readonly Dictionary<(string, int), (Image[] Frames, int Duration)> animations = new();
    public IReadOnlyList<Theme> Catalog { get; }

    public ThemeArt()
    {
        var json = File.ReadAllText(Path.Combine(root, "themes.json"));
        Catalog = JsonSerializer.Deserialize<Theme[]>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true })!;
    }

    public Theme Get(string? id) => Catalog.FirstOrDefault(t => t.Id == id) ?? Catalog.First(t => t.Id == "treecko");

    public Image Still(string id, int size)
    {
        if (stills.TryGetValue((id, size), out var cached)) return cached;
        using var image = Image.FromFile(Path.Combine(root, Get(id).Id + ".png"));
        return stills[(id, size)] = Scaled(image, size);
    }

    public Image Frame(string id, int size, long milliseconds)
    {
        if (!animations.TryGetValue((id, size), out var animation))
        {
            using var gif = Image.FromFile(Path.Combine(root, Get(id).Id + ".gif"));
            var dimension = FrameDimension.Time;
            var count = gif.GetFrameCount(dimension);
            var delays = gif.PropertyIdList.Contains(0x5100) ? gif.GetPropertyItem(0x5100)?.Value : null;
            var ends = new int[count];
            var duration = 0;
            for (var i = 0; i < count; i++)
            {
                var centiseconds = delays?.Length >= (i + 1) * 4 ? BitConverter.ToInt32(delays, i * 4) : 7;
                duration += Math.Clamp(centiseconds, 2, 100) * 10;
                ends[i] = duration;
            }
            var frames = new Image[Math.Clamp((int)Math.Ceiling(duration / 62.5), 1, 32)];
            var position = 0;
            for (var i = 0; i < frames.Length; i++)
            {
                while (i * duration / frames.Length >= ends[position]) position++;
                gif.SelectActiveFrame(dimension, position);
                frames[i] = Scaled(gif, size);
            }
            animations[(id, size)] = animation = (frames, duration);
        }
        var index = (int)(milliseconds % animation.Duration * animation.Frames.Length / animation.Duration);
        return animation.Frames[index];
    }

    private static Bitmap Scaled(Image source, int size)
    {
        var target = new Bitmap(size, size, PixelFormat.Format32bppPArgb);
        var factor = Math.Min((double)size / source.Width, (double)size / source.Height);
        var width = (int)Math.Round(source.Width * factor);
        var height = (int)Math.Round(source.Height * factor);
        using var graphics = Graphics.FromImage(target);
        graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
        graphics.DrawImage(source, (size - width) / 2, (size - height) / 2, width, height);
        return target;
    }

    public void Dispose()
    {
        foreach (var image in stills.Values) image.Dispose();
        foreach (var animation in animations.Values)
            foreach (var frame in animation.Frames) frame.Dispose();
    }
}
